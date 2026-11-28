import pytest

from app.core.errors import ProviderAuthError, ProviderRateLimitError, ProviderTimeoutError, ValidationError
from app.llm.fallback import Attempt, FallbackPolicy, execute_with_fallback
from app.llm.interfaces import LLMRequest, Message
from app.llm.structured_output import (
    extract_json,
    parse_structured_response,
    repair_prompt,
    validate_model,
)
from app.schemas.generation import ResumeContent


def test_extract_json_handles_fences_and_prose():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure, here it is: {"a": 2} hope that helps') == {"a": 2}
    assert extract_json('[{"a": 3}]') == [{"a": 3}]
    assert extract_json("no json here") is None


def test_parse_structured_response_enforces_required_fields():
    with pytest.raises(ValidationError):
        parse_structured_response("not json", {"required": ["summary"]})
    with pytest.raises(ValidationError):
        parse_structured_response('{"headline": "x"}', {"required": ["summary"]})
    assert parse_structured_response('{"summary": "x"}', {"required": ["summary"]})["summary"] == "x"


def test_validate_model_reports_field_errors():
    data = {"headline": "h", "summary": "s", "skills": [], "experience": [],
            "projects": [], "education": [], "certifications": [], "keywords_used": []}
    model = validate_model(data, ResumeContent)
    assert model.headline == "h"

    with pytest.raises(ValidationError) as exc:
        validate_model({"skills": "not-a-list"}, ResumeContent)
    assert exc.value.details["fields"]


def test_repair_prompt_contains_schema_and_previous_reply():
    prompt = repair_prompt("garbage", {"required": ["summary"]})
    assert "SCHEMA" in prompt and "garbage" in prompt


async def test_fallback_disabled_never_tries_second_provider():
    calls = []

    async def first():
        calls.append("first")
        raise ProviderTimeoutError("timeout")

    async def second():
        calls.append("second")
        return "ok"

    with pytest.raises(ProviderTimeoutError):
        await execute_with_fallback([Attempt("a", first), Attempt("b", second)],
                                    FallbackPolicy(enabled=False))
    assert calls == ["first"]


async def test_fallback_skips_on_auth_error():
    calls = []

    async def first():
        calls.append("first")
        raise ProviderAuthError("bad key")

    async def second():
        calls.append("second")
        return "ok"

    with pytest.raises(ProviderAuthError):
        await execute_with_fallback([Attempt("a", first), Attempt("b", second)],
                                    FallbackPolicy(enabled=True))
    assert calls == ["first"]


async def test_fallback_moves_down_chain_on_transient_errors():
    calls = []

    async def first():
        calls.append("first")
        raise ProviderRateLimitError("slow down")

    async def second():
        calls.append("second")
        raise ProviderTimeoutError("timeout")

    async def third():
        calls.append("third")
        return "ok"

    policy = FallbackPolicy(enabled=True, max_attempts=3)
    result = await execute_with_fallback(
        [Attempt("a", first), Attempt("b", second), Attempt("c", third)], policy)
    assert result == "ok"
    assert calls == ["first", "second", "third"]
    assert [a["status"] for a in policy.attempts_made] == ["error", "error", "success"]


async def test_no_attempts_raises_provider_error():
    from app.core.errors import ProviderError

    with pytest.raises(ProviderError):
        await execute_with_fallback([], FallbackPolicy())


def test_provider_capabilities_are_not_assumed():
    from app.llm.model_discovery import infer_capabilities

    assert infer_capabilities("text-embedding-3-small")["structured_output"] is False
    assert infer_capabilities("gpt-4o")["vision"] is True
    assert infer_capabilities("llama-3.1-8b")["json_schema"] is False
    assert infer_capabilities("gemini-2.0-flash")["max_context_tokens"] >= 128000
