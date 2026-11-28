"""Sarvam AI — Indian-language-first models over an OpenAI-compatible API."""
from __future__ import annotations

from typing import Optional

from app.llm.interfaces import ProviderCapabilities
from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class SarvamProvider(OpenAICompatibleProvider):
    provider_key = "sarvam"
    label = "Sarvam AI"
    default_base_url = "https://api.sarvam.ai/v1"
    default_model = "sarvam-m"
    default_models = ["sarvam-m", "sarvam-30b", "sarvam-105b"]
    supports_json_mode = True
    supports_tools = False

    async def get_capabilities(self, model: Optional[str] = None) -> ProviderCapabilities:
        caps = await super().get_capabilities(model)
        # Sarvam models accept json_object but not strict JSON-schema decoding.
        return caps.model_copy(update={"json_schema": False, "tool_calling": False})
