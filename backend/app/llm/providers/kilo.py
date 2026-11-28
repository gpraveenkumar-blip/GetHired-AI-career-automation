"""Kilo Gateway — OpenAI-compatible; anonymous access is limited to free models."""
from __future__ import annotations

from typing import Dict

from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class KiloProvider(OpenAICompatibleProvider):
    provider_key = "kilo"
    label = "Kilo Gateway"
    default_base_url = "https://ai-gateway.kilo.ai/api/v1"
    default_model = "kilo-auto/free"
    default_models = ["kilo-auto/free"]
    requires_api_key = False
    supports_tools = True

    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json", "Accept": "application/json"}
        headers.update(self.default_headers)
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        # Anonymous free tier: deliberately send no Authorization header at all.
        headers.update({k: v for k, v in (self.config.extra_headers or {}).items() if v})
        return headers
