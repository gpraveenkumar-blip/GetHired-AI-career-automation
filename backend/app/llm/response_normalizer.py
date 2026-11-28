"""Convert native provider payloads into the single internal LLMResponse shape."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.errors import ProviderError
from app.llm.interfaces import LLMResponse, Usage


def _content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    parts.append(item["text"])
                elif isinstance(item.get("text"), str):
                    parts.append(item["text"])
        return "".join(parts)
    return ""


def normalize_openai(data: Dict[str, Any], provider: str, model: str, latency_ms: int = 0) -> LLMResponse:
    choices = data.get("choices") or []
    if not choices:
        raise ProviderError(f"{provider} returned no choices")
    choice = choices[0] or {}
    message = choice.get("message") or {}
    text = _content_to_text(message.get("content"))
    if not text and isinstance(choice.get("text"), str):
        text = choice["text"]
    usage_raw = data.get("usage") or {}
    usage = Usage(
        prompt_tokens=int(usage_raw.get("prompt_tokens") or usage_raw.get("input_tokens") or 0),
        completion_tokens=int(usage_raw.get("completion_tokens") or usage_raw.get("output_tokens") or 0),
        total_tokens=int(usage_raw.get("total_tokens") or 0),
    )
    if not usage.total_tokens:
        usage.total_tokens = usage.prompt_tokens + usage.completion_tokens
    return LLMResponse(
        text=text.strip(), provider=provider, model=data.get("model") or model,
        usage=usage, finish_reason=choice.get("finish_reason"),
        latency_ms=latency_ms, raw=data,
    )


def normalize_gemini(data: Dict[str, Any], provider: str, model: str, latency_ms: int = 0) -> LLMResponse:
    candidates = data.get("candidates") or []
    if not candidates:
        blocked = (data.get("promptFeedback") or {}).get("blockReason")
        raise ProviderError(f"{provider} returned no candidates" + (f" (blocked: {blocked})" if blocked else ""))
    candidate = candidates[0] or {}
    parts = ((candidate.get("content") or {}).get("parts") or [])
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    meta = data.get("usageMetadata") or {}
    usage = Usage(
        prompt_tokens=int(meta.get("promptTokenCount") or 0),
        completion_tokens=int(meta.get("candidatesTokenCount") or 0),
        total_tokens=int(meta.get("totalTokenCount") or 0),
    )
    return LLMResponse(
        text=text.strip(), provider=provider, model=data.get("modelVersion") or model,
        usage=usage, finish_reason=candidate.get("finishReason"),
        latency_ms=latency_ms, raw=data,
    )


def normalize_anthropic(data: Dict[str, Any], provider: str, model: str, latency_ms: int = 0) -> LLMResponse:
    blocks = data.get("content") or []
    text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
    usage_raw = data.get("usage") or {}
    usage = Usage(
        prompt_tokens=int(usage_raw.get("input_tokens") or 0),
        completion_tokens=int(usage_raw.get("output_tokens") or 0),
        total_tokens=int(usage_raw.get("input_tokens") or 0) + int(usage_raw.get("output_tokens") or 0),
    )
    return LLMResponse(
        text=text.strip(), provider=provider, model=data.get("model") or model,
        usage=usage, finish_reason=data.get("stop_reason"),
        latency_ms=latency_ms, raw=data,
    )


def normalize_ollama(data: Dict[str, Any], provider: str, model: str, latency_ms: int = 0) -> LLMResponse:
    message = data.get("message") or {}
    text = _content_to_text(message.get("content")) or _content_to_text(data.get("response"))
    usage = Usage(
        prompt_tokens=int(data.get("prompt_eval_count") or 0),
        completion_tokens=int(data.get("eval_count") or 0),
        total_tokens=int(data.get("prompt_eval_count") or 0) + int(data.get("eval_count") or 0),
    )
    return LLMResponse(
        text=text.strip(), provider=provider, model=data.get("model") or model,
        usage=usage, finish_reason=data.get("done_reason"),
        latency_ms=latency_ms, raw=data,
    )


def extract_by_path(data: Any, path: Optional[str]) -> str:
    """Dotted path extraction for custom REST providers ("choices.0.message.content")."""
    if not path:
        return ""
    current = data
    for token in path.split("."):
        if isinstance(current, list):
            try:
                current = current[int(token)]
            except (ValueError, IndexError):
                return ""
        elif isinstance(current, dict):
            current = current.get(token)
        else:
            return ""
        if current is None:
            return ""
    return _content_to_text(current)
