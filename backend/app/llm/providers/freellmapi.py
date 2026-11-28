"""FreeLLMAPI — a self-hosted router that fronts dozens of free provider tiers.

It speaks the OpenAI chat-completions protocol, exposes an `auto` model that
follows its own internal fallback chain, and reports which upstream actually
served each request through the `X-Routed-Via` header.
"""
from __future__ import annotations

from typing import List

from app.core.errors import ProviderError
from app.llm.interfaces import ConnectionResult, ModelInfo
from app.llm.providers.openai_compatible import OpenAICompatibleProvider

AUTO_MODELS = ["auto", "auto:fast", "auto:smart", "auto:reliable"]


class FreeLLMAPIProvider(OpenAICompatibleProvider):
    provider_key = "freellmapi"
    label = "FreeLLMAPI"
    default_base_url = "http://localhost:3001/v1"
    default_model = "auto"
    default_models = AUTO_MODELS
    requires_api_key = True
    category = "gateway"
    supports_tools = True

    async def list_models(self) -> List[ModelInfo]:
        try:
            data = await self._get(self.models_path)
        except ProviderError:
            return [ModelInfo(id=m, display_name=m) for m in AUTO_MODELS]
        items = data.get("data") if isinstance(data, dict) else None
        models: List[ModelInfo] = []
        seen = set()
        for item in items or []:
            model_id = item.get("id") if isinstance(item, dict) else str(item)
            if not model_id or model_id in seen:
                continue
            seen.add(model_id)
            models.append(ModelInfo(id=str(model_id),
                                    display_name=str(item.get("name") or model_id) if isinstance(item, dict) else str(model_id)))
        # "auto" first, then the routing variants, then whatever the router advertises.
        by_id = {m.id: m for m in models}
        ordered = []
        for auto in AUTO_MODELS:
            ordered.append(by_id.pop(auto, ModelInfo(id=auto, display_name=auto)))
        ordered.extend(by_id.values())
        return ordered

    async def validate_connection(self) -> ConnectionResult:
        result = await super().validate_connection()
        if result.ok:
            try:
                usage = await self._get("/usage")
                if isinstance(usage, dict):
                    result.details["usage"] = usage
            except ProviderError:
                result.details["usage"] = {"available": False}
        elif "connection failed" in result.message.lower():
            result.message = (
                f"FreeLLMAPI is not reachable at {self.base_url}. Start the router "
                "(it listens on port 3001) and check the base URL."
            )
        return result
