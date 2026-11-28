"""Anthropic Claude adapter (Messages API)."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.llm.base import BaseProvider
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities
from app.llm.model_discovery import infer_capabilities
from app.llm.response_normalizer import normalize_anthropic


class AnthropicProvider(BaseProvider):
    provider_key = "anthropic"
    label = "Anthropic Claude"
    default_base_url = "https://api.anthropic.com/v1"
    default_model = "claude-3-5-sonnet-latest"
    default_models = ["claude-3-5-sonnet-latest", "claude-3-5-haiku-latest", "claude-3-opus-latest"]
    default_headers = {"anthropic-version": "2023-06-01"}

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        headers.update({k: v for k, v in (self.config.extra_headers or {}).items() if v})
        return headers

    def _build_payload(self, request: LLMRequest) -> Dict[str, Any]:
        system_chunks: List[str] = []
        messages: List[Dict[str, str]] = []
        for message in request.messages:
            if message.role == "system":
                system_chunks.append(message.content)
            else:
                messages.append({"role": message.role, "content": message.content})
        if not messages:
            messages = [{"role": "user", "content": "Continue."}]
        if request.metadata.get("json_instructions"):
            system_chunks.append("Respond with a single valid JSON object only. No prose, no code fences.")
        payload: Dict[str, Any] = {
            "model": request.model or self.default_model,
            "messages": messages,
            "max_tokens": request.max_tokens or 2048,
            "temperature": request.temperature,
        }
        if system_chunks:
            payload["system"] = "\n\n".join(system_chunks)
        return payload

    async def generate(self, request: LLMRequest) -> LLMResponse:
        payload = self._build_payload(request)
        started = time.perf_counter()
        data = await self._post("/messages", payload)
        latency = int((time.perf_counter() - started) * 1000)
        return normalize_anthropic(data, self.provider_key, payload["model"], latency)

    async def list_models(self) -> List[ModelInfo]:
        data = await self._get("/models", params={"limit": 100})
        models = []
        for item in data.get("data", []) or []:
            model_id = item.get("id")
            if not model_id:
                continue
            models.append(
                ModelInfo(
                    id=model_id,
                    display_name=item.get("display_name") or model_id,
                    context_window=item.get("max_input_tokens"),
                    capabilities=infer_capabilities(model_id),
                    raw={"type": item.get("type")},
                )
            )
        return models or [ModelInfo(id=m, display_name=m) for m in self.default_models]

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = infer_capabilities(model or self.default_model)
        return ProviderCapabilities(
            structured_output=True,   # prompt-driven JSON, validated locally
            json_schema=False,
            tool_calling=True,
            streaming=True,
            vision=True,
            model_listing=True,
            max_context_tokens=caps.get("max_context_tokens"),
        )
