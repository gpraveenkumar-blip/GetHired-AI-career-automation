"""Google Gemini adapter (generative language API, not OpenAI-compatible)."""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from app.core.errors import ProviderError
from app.llm.base import BaseProvider
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities
from app.llm.model_discovery import infer_capabilities
from app.llm.response_normalizer import normalize_gemini


class GeminiProvider(BaseProvider):
    provider_key = "gemini"
    label = "Google Gemini"
    default_base_url = "https://generativelanguage.googleapis.com/v1beta"
    default_model = "gemini-2.0-flash"
    default_models = ["gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"]
    default_headers = {"x-goog-api-key": ""}

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["x-goog-api-key"] = self.api_key
        headers.update({k: v for k, v in (self.config.extra_headers or {}).items() if v})
        return headers

    def _build_payload(self, request: LLMRequest) -> Dict[str, Any]:
        system_parts: List[str] = []
        contents: List[Dict[str, Any]] = []
        for message in request.messages:
            if message.role == "system":
                system_parts.append(message.content)
                continue
            contents.append({
                "role": "model" if message.role == "assistant" else "user",
                "parts": [{"text": message.content}],
            })
        generation_config: Dict[str, Any] = {
            "temperature": request.temperature,
            "maxOutputTokens": request.max_tokens,
        }
        if request.json_mode or request.metadata.get("json_instructions"):
            generation_config["responseMimeType"] = "application/json"
        schema = request.response_schema
        if schema and request.metadata.get("response_format", {}).get("type") == "json_schema":
            generation_config["responseSchema"] = _sanitize_schema(schema)
        payload: Dict[str, Any] = {"contents": contents, "generationConfig": generation_config}
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        return payload

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model or self.default_model
        payload = self._build_payload(request)
        started = time.perf_counter()
        data = await self._post(f"/models/{model}:generateContent", payload)
        latency = int((time.perf_counter() - started) * 1000)
        return normalize_gemini(data, self.provider_key, model, latency)

    async def list_models(self) -> List[ModelInfo]:
        data = await self._get("/models", params={"pageSize": 200})
        models: List[ModelInfo] = []
        for item in data.get("models", []) or []:
            name = str(item.get("name", "")).replace("models/", "")
            if not name:
                continue
            methods = item.get("supportedGenerationMethods") or []
            if methods and "generateContent" not in methods:
                continue
            models.append(
                ModelInfo(
                    id=name,
                    display_name=item.get("displayName") or name,
                    context_window=item.get("inputTokenLimit"),
                    capabilities=infer_capabilities(name),
                    raw={k: item.get(k) for k in ("description", "inputTokenLimit", "outputTokenLimit")},
                )
            )
        return models or [ModelInfo(id=m, display_name=m) for m in self.default_models]

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = infer_capabilities(model or self.default_model)
        return ProviderCapabilities(
            structured_output=True,
            json_schema=True,      # responseSchema
            tool_calling=True,
            streaming=True,
            vision=True,
            model_listing=True,
            max_context_tokens=caps.get("max_context_tokens"),
        )


def _sanitize_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Gemini accepts a subset of JSON Schema: drop unsupported keywords."""
    allowed = {"type", "format", "description", "nullable", "enum", "items", "properties", "required", "title"}
    if not isinstance(schema, dict):
        return {}
    out: Dict[str, Any] = {}
    for key, value in schema.items():
        if key not in allowed:
            continue
        if key == "properties" and isinstance(value, dict):
            out[key] = {k: _sanitize_schema(v) for k, v in value.items()}
        elif key == "items":
            out[key] = _sanitize_schema(value)
        elif key == "type" and isinstance(value, list):
            non_null = [v for v in value if v != "null"]
            out[key] = non_null[0] if non_null else "string"
            if "null" in value:
                out["nullable"] = True
        else:
            out[key] = value
    return out
