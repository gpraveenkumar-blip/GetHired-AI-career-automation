"""Adapter tests against mocked HTTP transports (no real network)."""
import json

import httpx
import pytest

from app.core.errors import ProviderAuthError, ProviderRateLimitError
from app.llm.interfaces import LLMRequest, Message, ProviderConfig
from app.llm.registry import create_provider


def _request(model="test-model", json_mode=False):
    return LLMRequest(messages=[Message(role="user", content="hello")], model=model,
                      json_mode=json_mode, max_tokens=64)


async def test_openai_adapter_generate_and_models():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-4o-mini"}, {"id": "text-embedding-3-small"}]})
        return httpx.Response(200, json={
            "model": "gpt-4o-mini",
            "choices": [{"message": {"content": "hello back"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
        })

    provider = create_provider(
        ProviderConfig(provider_key="openai", api_key="sk-test", base_url="https://api.openai.com/v1"),
        transport=httpx.MockTransport(handler))
    response = await provider.generate(_request("gpt-4o-mini"))
    assert response.text == "hello back"
    assert response.usage.total_tokens == 5
    assert response.provider == "openai"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["url"].endswith("/chat/completions")

    models = await provider.list_models()
    assert [m.id for m in models] == ["gpt-4o-mini", "text-embedding-3-small"]


async def test_openai_auth_error_mapped():
    provider = create_provider(
        ProviderConfig(provider_key="openai", api_key="bad", base_url="https://api.openai.com/v1"),
        transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"error": {"message": "Invalid key"}})))
    with pytest.raises(ProviderAuthError):
        await provider.generate(_request())


async def test_openai_rate_limit_mapped():
    provider = create_provider(
        ProviderConfig(provider_key="groq", api_key="k", base_url="https://api.groq.com/openai/v1",
                       max_retries=0),
        transport=httpx.MockTransport(lambda r: httpx.Response(429, json={"error": {"message": "slow down"}})))
    with pytest.raises(ProviderRateLimitError):
        await provider.generate(_request())


async def test_gemini_adapter():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"models": [
                {"name": "models/gemini-2.0-flash", "displayName": "Gemini 2 Flash",
                 "inputTokenLimit": 1000000, "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/embedding-001", "supportedGenerationMethods": ["embedContent"]},
            ]})
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={
            "candidates": [{"content": {"parts": [{"text": "gemini says hi"}]}, "finishReason": "STOP"}],
            "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 3, "totalTokenCount": 7},
        })

    provider = create_provider(
        ProviderConfig(provider_key="gemini", api_key="AIza-test",
                       base_url="https://generativelanguage.googleapis.com/v1beta"),
        transport=httpx.MockTransport(handler))
    response = await provider.generate(_request("gemini-2.0-flash"))
    assert response.text == "gemini says hi"
    assert captured["body"]["contents"][0]["parts"][0]["text"] == "hello"

    models = await provider.list_models()
    assert [m.id for m in models] == ["gemini-2.0-flash"]


async def test_anthropic_adapter():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "claude-3-5-sonnet-latest",
                                                       "display_name": "Claude 3.5 Sonnet"}]})
        captured["body"] = json.loads(request.content)
        captured["version"] = request.headers.get("anthropic-version")
        return httpx.Response(200, json={
            "content": [{"type": "text", "text": "claude says hi"}],
            "model": "claude-3-5-sonnet-latest", "stop_reason": "end_turn",
            "usage": {"input_tokens": 5, "output_tokens": 4},
        })

    provider = create_provider(
        ProviderConfig(provider_key="anthropic", api_key="sk-ant", base_url="https://api.anthropic.com/v1"),
        transport=httpx.MockTransport(handler))
    request = LLMRequest(messages=[Message(role="system", content="be brief"),
                                   Message(role="user", content="hello")], model="claude-3-5-sonnet-latest")
    response = await provider.generate(request)
    assert response.text == "claude says hi"
    assert captured["body"]["system"] == "be brief"
    assert captured["version"] == "2023-06-01"
    assert (await provider.list_models())[0].id == "claude-3-5-sonnet-latest"


async def test_ollama_adapter():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}]})
        body = json.loads(request.content)
        assert body["stream"] is False
        return httpx.Response(200, json={"model": "llama3.2", "message": {"content": "local hi"},
                                         "done_reason": "stop", "prompt_eval_count": 6, "eval_count": 4})

    provider = create_provider(
        ProviderConfig(provider_key="ollama", base_url="http://localhost:11434"),
        transport=httpx.MockTransport(handler))
    response = await provider.generate(_request("llama3.2"))
    assert response.text == "local hi"
    assert response.usage.total_tokens == 10
    assert (await provider.list_models())[0].id == "llama3.2:latest"
    assert (await provider.validate_connection()).ok is True


async def test_custom_provider_with_response_path():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/models":
            return httpx.Response(200, json={"models": ["custom-large"]})
        return httpx.Response(200, json={"output": {"text": "custom hi"}})

    provider = create_provider(
        ProviderConfig(provider_key="custom", base_url="https://custom.example.com", api_key="k",
                       auth_type="header", auth_header="X-Token",
                       extra_config={"chat_path": "/api/chat", "models_path": "/api/models",
                                     "response_text_path": "output.text"}),
        transport=httpx.MockTransport(handler))
    response = await provider.generate(_request())
    assert response.text == "custom hi"
    assert (await provider.list_models())[0].id == "custom-large"


async def test_sarvam_uses_openai_protocol():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(404, json={"error": "not found"})
        return httpx.Response(200, json={"model": "sarvam-m",
                                         "choices": [{"message": {"content": "namaste"}}]})

    provider = create_provider(
        ProviderConfig(provider_key="sarvam", api_key="sk-sarvam", base_url="https://api.sarvam.ai/v1"),
        transport=httpx.MockTransport(handler))
    assert (await provider.generate(_request("sarvam-m"))).text == "namaste"
    # Falls back to curated models when the provider has no listing endpoint.
    models = await provider.list_models()
    assert "sarvam-m" in [m.id for m in models]
