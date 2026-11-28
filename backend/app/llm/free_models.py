"""Free-model policy for OpenRouter.

OpenRouter's free variants are separate catalogue entries whose IDs end in
":free". This module is the single place that decides what "free" means, so the
adapter, the model list and the API layer all agree.
"""
from __future__ import annotations

from typing import Iterable, List, TypeVar

from app.core.config import settings
from app.core.errors import ValidationError
from app.llm.interfaces import ModelInfo

FREE_SUFFIX = ":free"
# OpenRouter's own auto-router, which only routes to free models.
FREE_ROUTER_ID = "openrouter/free"

T = TypeVar("T", bound=ModelInfo)


def is_free_model(model_id: str | None) -> bool:
    model = (model_id or "").strip().lower()
    return model.endswith(FREE_SUFFIX) or model == FREE_ROUTER_ID


def filter_free_models(models: Iterable[T]) -> List[T]:
    return [m for m in models if is_free_model(m.id)]


def assert_model_allowed(provider_key: str | None, model_id: str | None) -> None:
    """Reject a paid OpenRouter model when free-only mode is enabled."""
    if provider_key != "openrouter" or not settings.OPENROUTER_FREE_ONLY:
        return
    if model_id and not is_free_model(model_id):
        raise ValidationError(
            f"'{model_id}' is a paid OpenRouter model. Free-only mode is enabled.",
            details={
                "allowed": "model IDs ending in ':free'",
                "hint": "Set OPENROUTER_FREE_ONLY=false to allow paid models.",
            },
        )
