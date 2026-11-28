"""Structured output handling: extract, validate, repair.

No AI output is ever trusted: JSON is parsed, schema-validated and only then used.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional, Type

from pydantic import BaseModel, ValidationError as PydanticValidationError

from app.core.errors import ValidationError

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def extract_json(text: str) -> Optional[Any]:
    """Best-effort JSON extraction from a model response (never executes content)."""
    if not text:
        return None
    candidates = []
    fenced = _FENCE_RE.search(text)
    if fenced:
        candidates.append(fenced.group(1).strip())
    candidates.append(text.strip())
    for start, end in (("{", "}"), ("[", "]")):
        first, last = text.find(start), text.rfind(end)
        if first != -1 and last > first:
            candidates.append(text[first:last + 1])
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except (ValueError, TypeError):
            continue
    return None


def preview(text: str, limit: int = 280) -> str:
    """Short, safe excerpt of a model reply, for error details."""
    cleaned = (text or "").strip().replace("\n", " ")
    return cleaned[:limit] + ("…" if len(cleaned) > limit else "")


def parse_structured_response(text: str, schema: Dict[str, Any] | None = None,
                             strict: bool = True) -> Dict[str, Any]:
    data = extract_json(text)
    if data is None:
        raise ValidationError(
            "The AI response was not valid JSON",
            details={"raw_preview": preview(text), "hint": "Switch this task to a model that follows JSON instructions."},
        )
    if not isinstance(data, dict):
        raise ValidationError("The AI response must be a JSON object",
                              details={"raw_preview": preview(text)})
    if schema:
        required = schema.get("required") or []
        missing = [key for key in required if key not in data]
        if missing:
            # Models frequently wrap the payload in a single key: {"resume": {...}}
            for value in data.values():
                if isinstance(value, dict) and all(key in value for key in required):
                    return value
            if strict:
                raise ValidationError(
                    f"AI response is missing required fields: {', '.join(missing)}",
                    details={"missing": missing, "raw_preview": preview(text)},
                )
    return data


def validate_model(data: Dict[str, Any], model_cls: Type[BaseModel],
                   raw_text: str | None = None) -> BaseModel:
    try:
        return model_cls.model_validate(data)
    except PydanticValidationError as exc:
        errors = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
            for e in exc.errors()[:8]
        ]
        details: Dict[str, Any] = {"fields": errors}
        if raw_text:
            details["raw_preview"] = preview(raw_text)
        raise ValidationError("AI output did not match the expected structure", details=details)


def repair_prompt(raw_text: str, schema: Dict[str, Any]) -> str:
    return (
        "Your previous reply could not be parsed as JSON matching the required schema.\n"
        "Return ONLY valid JSON, no prose, no markdown fences, with exactly these keys.\n"
        f"SCHEMA:\n{json.dumps(schema)[:4000]}\n\nPREVIOUS REPLY:\n{raw_text[:4000]}"
    )
