"""Fully custom REST provider.

Everything is configurable: base URL, chat path, models path, auth header,
extra headers, model identifier and the JSON path that carries the generated
text. Nothing here assumes the OpenAI response shape unless you leave the
default path in place.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.core.errors import ProviderError
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities, Usage
from app.llm.model_discovery import infer_capabilities
from app.llm.providers.openai_compatible import OpenAICompatibleProvider
from app.llm.response_normalizer import extract_by_path, normalize_openai


class CustomProvider(OpenAICompatibleProvider):
    provider_key = "custom"
    label = "Custom REST provider"
    default_base_url = ""
    default_model = "default"
    requires_api_key = False
    category = "custom"

    @property
    def _chat_path(self) -> str:
        return str(self.config.extra_config.get("chat_path") or "/v1/chat/completions")

    @property
    def _models_path(self) -> str:
        return str(self.config.extra_config.get("models_path") or "/v1/models")

    @property
    def _text_path(self) -> str:
        return str(self.config.extra_config.get("response_text_path") or "choices.0.message.content")

    def build_payload(self, request: LLMRequest) -> Dict[str, Any]:
        template = self.config.extra_config.get("request_template")
        base = super().build_payload(request)
        if isinstance(template, dict) and template:
            merged = dict(template)
            merged.setdefault("model", base["model"])
            merged.setdefault("messages", base["messages"])
            if "temperature" not in merged:
                merged["temperature"] = base["temperature"]
            return merged
        return base

    async def generate(self, request: LLMRequest) -> LLMResponse:
        payload = self.build_payload(request)
        model = payload.get("model") or request.model or self.default_model
        started = time.perf_counter()
        data = await self._post(self._chat_path, payload)
        latency = int((time.perf_counter() - started) * 1000)
        if self.config.extra_config.get("response_text_path"):
            text = extract_by_path(data, self._text_path)
            if not text:
                raise ProviderError(
                    f"{self.label}: no text found at '{self._text_path}' in the provider response"
                )
            return LLMResponse(text=text.strip(), provider=self.provider_key, model=str(model),
                               usage=Usage(), latency_ms=latency, raw=data)
        return normalize_openai(data, self.provider_key, str(model), latency)

    async def list_models(self) -> List[ModelInfo]:
        try:
            data = await self._get(self._models_path)
        except ProviderError:
            configured = self.config.extra_config.get("models")
            if isinstance(configured, list) and configured:
                return [ModelInfo(id=str(m), display_name=str(m)) for m in configured]
            return []
        items = data if isinstance(data, list) else data.get("data") or data.get("models") or []
        models = []
        for item in items:
            if isinstance(item, str):
                models.append(ModelInfo(id=item, display_name=item))
            elif isinstance(item, dict):
                model_id = item.get("id") or item.get("name")
                if model_id:
                    models.append(ModelInfo(id=str(model_id), display_name=str(item.get("name") or model_id),
                                            raw=item))
        if not models:
            configured = self.config.extra_config.get("models")
            if isinstance(configured, list):
                models = [ModelInfo(id=str(m), display_name=str(m)) for m in configured]
        return models

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = infer_capabilities(model or self.default_model)
        overrides = self.config.extra_config.get("capabilities") or {}
        return ProviderCapabilities(
            structured_output=bool(overrides.get("structured_output", True)),
            json_schema=bool(overrides.get("json_schema", False)),
            tool_calling=bool(overrides.get("tool_calling", False)),
            streaming=bool(overrides.get("streaming", False)),
            vision=bool(overrides.get("vision", False)),
            model_listing=True,
            max_context_tokens=overrides.get("max_context_tokens") or caps.get("max_context_tokens"),
        )
