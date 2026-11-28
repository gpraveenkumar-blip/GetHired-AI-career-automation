"""OpenCode Zen — OpenAI-compatible gateway with rotating promotional free models."""
from __future__ import annotations

from typing import Dict

from app.core.config import settings
from app.core.errors import ProviderAuthError
from app.llm.interfaces import LLMRequest, LLMResponse
from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class OpenCodeProvider(OpenAICompatibleProvider):
    provider_key = "opencode"
    label = "OpenCode Zen"
    default_base_url = "https://opencode.ai/zen/v1"
    default_model = "big-pickle"
    default_models = ["big-pickle"]
    requires_api_key = False
    supports_tools = True

    def _headers(self) -> Dict[str, str]:
        headers = super()._headers()
        if not self.api_key and settings.OPENCODE_ALLOW_PUBLIC:
            # Unofficial keyless path: the gateway serves only zero-cost models.
            headers["Authorization"] = "Bearer public"
        return headers

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if not self.api_key and not settings.OPENCODE_ALLOW_PUBLIC:
            raise ProviderAuthError(
                "OpenCode Zen needs an API key. Set OPENCODE_ALLOW_PUBLIC=true only if you "
                "accept the unofficial keyless free tier."
            )
        return await super().generate(request)
