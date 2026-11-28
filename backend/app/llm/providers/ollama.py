"""Ollama native API adapter (/api/chat, /api/tags)."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.core.errors import ProviderError
from app.llm.base import BaseProvider
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities
from app.llm.model_discovery import infer_capabilities
from app.llm.response_normalizer import normalize_ollama


class OllamaProvider(BaseProvider):
    provider_key = "ollama"
    label = "Ollama"
    default_base_url = "http://localhost:11434"
    default_model = "llama3.2"
    default_models = []
    requires_api_key = False
    is_local = True
    category = "local"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        payload: Dict[str, Any] = {
            "model": model,
            "messages": [m.model_dump() for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens},
        }
        if request.metadata.get("json_instructions") or request.json_mode:
            payload["format"] = "json"
        started = time.perf_counter()
        data = await self._post("/api/chat", payload)
        latency = int((time.perf_counter() - started) * 1000)
        return normalize_ollama(data, self.provider_key, model, latency)

    async def list_models(self) -> List[ModelInfo]:
        data = await self._get("/api/tags")
        models = []
        for item in data.get("models", []) or []:
            name = item.get("name") or item.get("model")
            if not name:
                continue
            models.append(
                ModelInfo(
                    id=str(name),
                    display_name=str(name),
                    capabilities=infer_capabilities(str(name)),
                    raw={k: v for k, v in item.items() if k in ("size", "digest", "modified_at", "details")},
                )
            )
        return models

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = infer_capabilities(model or self.default_model)
        return ProviderCapabilities(
            structured_output=True,   # Ollama "format": "json"
            json_schema=False,
            tool_calling=False,
            streaming=True,
            vision=bool(caps.get("vision")),
            model_listing=True,
            max_context_tokens=caps.get("max_context_tokens"),
            notes="Uses Ollama's native /api/chat with format=json for structured output.",
        )
