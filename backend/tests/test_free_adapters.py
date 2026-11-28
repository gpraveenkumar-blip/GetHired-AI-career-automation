"""Adapters for the free gateways: auth headers and response handling."""
import json

import httpx
import pytest

from app.core.config import settings
from app.core.errors import ProviderAuthError
from app.llm.interfaces import LLMRequest, Message, ProviderConfig
from app.llm.registry import create_provider

CHAT_OK = {"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
           "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3}}


def _req(model):
    return LLMRequest(messages=[Message(role="user", content="hi")], model=model)


async def test_freellmapi_adapter_and_routed_via_header():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "auto"}, {"id": "gemini-2.5-flash"}]})
        assert request.headers["authorization"] == "Bearer freellmapi-key"
        return httpx.Response(200, json={**CHAT_OK, "model": "auto"},
                              headers={"x-routed-via": "groq/openai/gpt-oss-120b"})

    provider = create_provider(
        ProviderConfig(provider_key="freellmapi", api_key="freellmapi-key",
                       base_url="http://localhost:3001/v1"),
        transport=httpx.MockTransport(handler))
    models = await provider.list_models()
    ids = [m.id for m in models]
    assert ids[0] == "auto"
    assert "gemini-2.5-flash" in ids
    assert "auto:fast" in ids

    response = await provider.generate(_req("auto"))
    assert response.text == "ok"
    assert response.raw["_routed_via"] == "groq/openai/gpt-oss-120b"


async def test_opencode_requires_key_or_public_flag(monkeypatch):
    monkeypatch.setattr(settings, "OPENCODE_ALLOW_PUBLIC", False)
    provider = create_provider(
        ProviderConfig(provider_key="opencode", base_url="https://opencode.ai/zen/v1"),
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=CHAT_OK)))
    with pytest.raises(ProviderAuthError):
        await provider.generate(_req("big-pickle"))

    monkeypatch.setattr(settings, "OPENCODE_ALLOW_PUBLIC", True)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=CHAT_OK)

    provider = create_provider(
        ProviderConfig(provider_key="opencode", base_url="https://opencode.ai/zen/v1"),
        transport=httpx.MockTransport(handler))
    await provider.generate(_req("big-pickle"))
    assert seen["auth"] == "Bearer public"


async def test_kilo_anonymous_sends_no_authorization_header():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=CHAT_OK)

    provider = create_provider(
        ProviderConfig(provider_key="kilo", base_url="https://ai-gateway.kilo.ai/api/v1"),
        transport=httpx.MockTransport(handler))
    await provider.generate(_req("kilo-auto/free"))
    assert seen["auth"] is None


async def test_kilo_with_key_sends_bearer():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=CHAT_OK)

    provider = create_provider(
        ProviderConfig(provider_key="kilo", api_key="kilo-jwt",
                       base_url="https://ai-gateway.kilo.ai/api/v1"),
        transport=httpx.MockTransport(handler))
    await provider.generate(_req("kilo-auto/free"))
    assert seen["auth"] == "Bearer kilo-jwt"


async def test_groq_retry_after_is_captured():
    from app.core.errors import ProviderRateLimitError

    provider = create_provider(
        ProviderConfig(provider_key="groq", api_key="k", base_url="https://api.groq.com/openai/v1",
                       max_retries=0),
        transport=httpx.MockTransport(
            lambda r: httpx.Response(429, json={"error": {"message": "rate"}},
                                     headers={"retry-after": "2"})))
    with pytest.raises(ProviderRateLimitError) as exc:
        await provider.generate(_req("openai/gpt-oss-120b"))
    assert exc.value.details["retry_after"] == 2.0


async def test_model_list_is_filtered_to_free_on_refresh(client, auth, monkeypatch):
    """Discovery keeps only free models for a free-tier provider."""
    from app.llm.manager import ProviderManager
    from app.llm.registry import get_spec
    from app.models.ai import AiProvider

    provider = (await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "openrouter", "name": "OR", "api_key": "sk-or-test"})).json()

    async def fake_models(self):
        from app.llm.interfaces import ModelInfo
        return [ModelInfo(id="vendor/free-one:free"), ModelInfo(id="openai/gpt-4o-mini")]

    monkeypatch.setattr(get_spec("openrouter").adapter, "list_models", fake_models)
    from app.database.session import get_session_factory

    factory = get_session_factory()
    async with factory() as db:
        record = await db.get(AiProvider, provider["id"])
        models = await ProviderManager(db).refresh_models(record)
        assert [m.model_id for m in models] == ["vendor/free-one:free"]
