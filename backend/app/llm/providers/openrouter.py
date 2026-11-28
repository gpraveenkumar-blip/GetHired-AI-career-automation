"""OpenRouter — free variants are separate catalogue entries ending in ":free"."""
from __future__ import annotations

from app.llm.free_tiers import assert_model_allowed
from app.llm.interfaces import LLMRequest
from app.llm.providers.openai_compatible import OpenAICompatibleProvider


class OpenRouterProvider(OpenAICompatibleProvider):
    provider_key = "openrouter"
    label = "OpenRouter"
    default_base_url = "https://openrouter.ai/api/v1"
    default_model = "meta-llama/llama-3.3-70b-instruct:free"
    default_models = ["meta-llama/llama-3.3-70b-instruct:free"]
    default_headers = {"HTTP-Referer": "https://gethired.app", "X-Title": "GetHired"}
    supports_tools = True

    def _resolve_model(self, request: LLMRequest) -> str:
        model = super()._resolve_model(request)
        assert_model_allowed(self.provider_key, model)
        return model
