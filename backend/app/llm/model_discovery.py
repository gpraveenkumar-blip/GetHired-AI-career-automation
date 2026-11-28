"""Capability inference and model discovery.

We never assume every model supports JSON-schema, tools, vision or long context:
capabilities are inferred per model id, then confirmed by the provider's own
metadata when it exposes any.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.llm.interfaces import ModelInfo

_CONTEXT_HINTS = [
    (r"gemini-2|gemini-1\.5", 1_000_000),
    (r"gemini", 128_000),
    (r"claude-3|claude-4|claude-sonnet|claude-opus", 200_000),
    (r"gpt-4\.1|gpt-5", 1_000_000),
    (r"gpt-4o|gpt-4-turbo", 128_000),
    (r"gpt-3\.5", 16_385),
    (r"o1|o3|o4", 200_000),
    (r"llama-?3\.[123]", 128_000),
    (r"llama", 8_192),
    (r"mistral-large", 128_000),
    (r"mixtral", 32_768),
    (r"qwen", 32_768),
    (r"deepseek", 64_000),
    (r"sarvam", 32_768),
    (r"phi-?[34]", 128_000),
]

_VISION_HINTS = re.compile(r"vision|gpt-4o|gpt-4\.1|gemini|claude-3|claude-4|llava|qwen2?-vl|pixtral|minicpm-v|internvl", re.I)
_JSON_SCHEMA_HINTS = re.compile(r"gpt-4o|gpt-4\.1|gpt-5|o3|o4|gemini-2|claude-sonnet-4|mistral-large|qwen2\.5|deepseek", re.I)
_NO_JSON = re.compile(r"embed|whisper|tts|dall-e|moderation|rerank|guard", re.I)


def infer_capabilities(model_id: str) -> Dict[str, Any]:
    model = (model_id or "").lower()
    if _NO_JSON.search(model):
        return {"structured_output": False, "json_schema": False, "vision": False, "max_context_tokens": None}
    context = None
    for pattern, size in _CONTEXT_HINTS:
        if re.search(pattern, model):
            context = size
            break
    return {
        "structured_output": True,
        "json_schema": bool(_JSON_SCHEMA_HINTS.search(model)),
        "tool_calling": not bool(re.search(r"embed|whisper", model)),
        "streaming": True,
        "vision": bool(_VISION_HINTS.search(model)),
        "max_context_tokens": context,
    }


def merge_provider_metadata(model: ModelInfo) -> ModelInfo:
    """Prefer provider-declared limits over our heuristics."""
    inferred = infer_capabilities(model.id)
    if model.context_window:
        inferred["max_context_tokens"] = model.context_window
    merged = {**inferred, **(model.capabilities or {})}
    return model.model_copy(update={"capabilities": merged})


def discover_models(models: List[ModelInfo]) -> List[ModelInfo]:
    seen = set()
    out: List[ModelInfo] = []
    for m in models:
        if not m.id or m.id in seen:
            continue
        seen.add(m.id)
        out.append(merge_provider_metadata(m))
    return sorted(out, key=lambda m: m.id)
