"""Base adapter for the OpenAI chat-completions protocol.

Most cloud providers (OpenAI, Groq, OpenRouter, DeepSeek, Mistral, Together,
Fireworks, Cerebras, Sarvam) and all local OpenAI-compatible servers (LM Studio,
vLLM, llama.cpp, LocalAI) speak this protocol, so they reuse this adapter.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.core.errors import ProviderError
from app.llm.base import BaseProvider
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities
from app.llm.model_discovery import infer_capabilities
from app.llm.response_normalizer import normalize_openai


class OpenAICompatibleProvider(BaseProvider):
    provider_key = "openai_compatible"
    label = "OpenAI-compatible endpoint"
    chat_path = "/chat/completions"
    models_path = "/models"
    default_model = "gpt-4o-mini"
    supports_json_mode = True
    supports_streaming = True
    supports_tools = True

    def _resolve_model(self, request: LLMRequest) -> str:
        return request.model or (self.default_models[0] if self.default_models else self.default_model)

    def build_payload(self, request: LLMRequest) -> Dict[str, Any]:
        messages = [m.model_dump() for m in request.messages]
        if request.metadata.get("json_instructions"):
            instruction = (
                "Respond with a single valid JSON object only. No markdown, no code fences, no commentary."
            )
            if messages and messages[0]["role"] == "system":
                messages[0]["content"] = f"{messages[0]['content']}\n\n{instruction}"
            else:
                messages.insert(0, {"role": "system", "content": instruction})
        payload: Dict[str, Any] = {
            "model": self._resolve_model(request),
            "messages": messages,
            "temperature": request.temperature,
            "stream": False,
        }
        if request.max_tokens:
            payload["max_tokens"] = request.max_tokens
        response_format = request.metadata.get("response_format")
        if response_format:
            payload["response_format"] = response_format
        return payload

    async def generate(self, request: LLMRequest) -> LLMResponse:
        payload = self.build_payload(request)
        started = time.perf_counter()
        data = await self._post(self.chat_path, payload)
        latency = int((time.perf_counter() - started) * 1000)
        return normalize_openai(data, self.provider_key, payload["model"], latency)

    async def list_models(self) -> List[ModelInfo]:
        try:
            data = await self._get(self.models_path)
        except ProviderError:
            # Some gateways expose no /models route; curated defaults keep the UI usable.
            return [ModelInfo(id=m, display_name=m) for m in self.default_models]
        items = data.get("data") if isinstance(data, dict) else None
        if items is None and isinstance(data, dict) and isinstance(data.get("models"), list):
            items = data["models"]
        models: List[ModelInfo] = []
        for item in items or []:
            if isinstance(item, str):
                models.append(ModelInfo(id=item, display_name=item))
                continue
            if not isinstance(item, dict):
                continue
            model_id = item.get("id") or item.get("name") or item.get("model")
            if not model_id:
                continue
            models.append(
                ModelInfo(
                    id=str(model_id),
                    display_name=str(item.get("name") or model_id),
                    context_window=item.get("context_window") or item.get("context_length"),
                    capabilities=infer_capabilities(str(model_id)),
                    raw=item,
                )
            )
        if not models:
            models = [ModelInfo(id=m, display_name=m) for m in self.default_models]
        return sorted(models, key=lambda m: m.id)

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = infer_capabilities(model or self._resolve_model(LLMRequest(messages=[])))
        return ProviderCapabilities(
            structured_output=self.supports_json_mode and bool(caps.get("structured_output", True)),
            json_schema=bool(caps.get("json_schema", False)),
            tool_calling=self.supports_tools,
            streaming=self.supports_streaming,
            vision=bool(caps.get("vision", False)),
            model_listing=True,
            max_context_tokens=caps.get("max_context_tokens"),
        )
