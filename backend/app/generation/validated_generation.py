"""Run a structured generation with automatic repair attempts.

Free-tier models fail in three predictable ways: invalid JSON, JSON with the
wrong shape, and valid JSON that is semantically empty (no roles, no projects).
All three are retried once with a targeted repair instruction. A truncated
reply (finish_reason=length) is retried with a shorter-output instruction.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Type

from pydantic import BaseModel

from app.core.errors import ValidationError
from app.llm.interfaces import LLMRequest, Message
from app.llm.router import ModelRouter, RouteResult
from app.llm.structured_output import repair_prompt, validate_model

TRUNCATED_REASONS = {"length", "max_tokens", "max_output_tokens", "incomplete"}


async def generate_content(
    router: ModelRouter,
    *,
    user_id: str,
    task: str,
    system: str,
    prompt: str,
    schema: Dict[str, Any],
    model_cls: Type[BaseModel],
    temperature: float = 0.3,
    max_tokens: int = 4000,
    transport=None,
    provider_id: Optional[str] = None,
    model_override: Optional[str] = None,
    attempts: int = 2,
    semantic_check: Optional[Callable[[BaseModel], Optional[str]]] = None,
) -> tuple[BaseModel, RouteResult]:
    current_prompt = prompt
    last_error: Optional[ValidationError] = None

    for attempt in range(max(1, attempts)):
        is_last = attempt >= attempts - 1
        try:
            result = await router.run(
                user_id,
                task,
                lambda model, p=current_prompt: LLMRequest(
                    messages=[Message(role="user", content=p)],
                    model=model,
                    temperature=temperature,
                    max_tokens=max_tokens,
                ).with_system(system),
                schema=schema,
                transport=transport,
                provider_id=provider_id,
                model_override=model_override,
            )
        except ValidationError as exc:
            # The provider replied, but the reply could not be parsed at all.
            last_error = exc
            if is_last:
                raise
            current_prompt = repair_prompt("", schema) + f"\n\nADDITIONAL PROBLEM: {exc.message}"
            continue
        truncated = (result.response.finish_reason or "").lower() in TRUNCATED_REASONS

        try:
            content = validate_model(result.response.structured or {}, model_cls,
                                     raw_text=result.response.text)
            problem = semantic_check(content) if semantic_check else None
            if problem:
                raise ValidationError(problem, details={"reason": "incomplete_content"})
            if truncated and not is_last:
                raise ValidationError("The model stopped before finishing the answer.",
                                      details={"reason": "truncated"})
            return content, result
        except ValidationError as exc:
            last_error = exc
            if is_last:
                raise
            repair = repair_prompt(result.response.text or "", schema)
            if exc.details.get("reason") == "truncated":
                repair += ("\n\nYour previous reply was cut off. Return a shorter but COMPLETE JSON "
                           "object: at most 2 bullets per role and 2 projects.")
            else:
                repair += (f"\n\nADDITIONAL PROBLEM: {exc.message}\n"
                           "Do not return empty strings or a blank skeleton: every field must contain "
                           "real content copied from the candidate profile.")
            current_prompt = repair

    raise last_error or ValidationError("Generation failed")
