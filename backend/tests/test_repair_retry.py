"""One automatic repair retry when a model returns the wrong shape."""
import json

import pytest

from app.core.errors import ValidationError
from app.generation.validated_generation import generate_content
from app.llm.interfaces import LLMResponse
from app.llm.router import RouteResult
from app.llm.structured_output import parse_structured_response, validate_model
from app.schemas.generation import ResumeContent

SCHEMA = {"type": "object", "required": ["headline", "summary"], "properties": {}}
GOOD = {"headline": "Backend Engineer", "summary": "Builds FastAPI services.",
        "skills": ["Python"],
        "experience": [{"company": "Acme Corp", "title": "Software Engineer",
                        "dates": "2022 - Present", "bullets": ["Built FastAPI services."]}],
        "projects": [{"name": "Career API", "technologies": ["FastAPI"],
                      "bullets": ["Designed a routing layer."]}],
        "education": []}
BAD = {"headline": "Backend Engineer", "summary": "x", "skills": "Python, FastAPI",
       "experience": "not-a-list"}


class FakeRouter:
    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = 0
        self.prompts = []

    async def run(self, user_id, task, build_request, **kwargs):
        request = build_request("fake-model")
        self.prompts.append(request.messages[-1].content)
        entry = self.payloads[min(self.calls, len(self.payloads) - 1)]
        payload, finish_reason = entry if isinstance(entry, tuple) else (entry, "stop")
        self.calls += 1
        response = LLMResponse(
            text=payload if isinstance(payload, str) else json.dumps(payload),
            provider="fake", model="fake-model",
            structured=payload if isinstance(payload, dict) else None,
            finish_reason=finish_reason,
        )
        return RouteResult(response=response, provider_key="fake", model="fake-model",
                           provider_name="Fake", fallback_used=False)


def test_nested_payload_is_unwrapped():
    wrapped = {"resume": GOOD}
    assert parse_structured_response(json.dumps(wrapped), SCHEMA) == GOOD


def test_validation_error_carries_raw_preview():
    with pytest.raises(ValidationError) as exc:
        validate_model({"skills": "Python"}, ResumeContent, raw_text='{"skills": "Python"}')
    assert "raw_preview" in exc.value.details
    assert "Python" in exc.value.details["raw_preview"]


async def test_retry_succeeds_on_second_attempt():
    router = FakeRouter([BAD, GOOD])
    content, result = await generate_content(
        router, user_id="u1", task="resume", system="sys", prompt="write a resume",
        schema=SCHEMA, model_cls=ResumeContent,
    )
    assert router.calls == 2
    assert content.headline == "Backend Engineer"
    assert "could not be parsed as JSON" in router.prompts[1]


async def test_retry_gives_up_after_two_attempts():
    router = FakeRouter([BAD])
    with pytest.raises(ValidationError):
        await generate_content(
            router, user_id="u1", task="resume", system="sys", prompt="write a resume",
            schema=SCHEMA, model_cls=ResumeContent,
        )
    assert router.calls == 2


async def test_api_returns_422_with_preview(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(conftest.RESUME_PAYLOAD)
    payload["skills"] = "Python, FastAPI"
    payload["experience"] = "not-a-list"
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer",
        "job_description": "Python, FastAPI, PostgreSQL. Ship backend services. " * 2})
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    assert details["fields"]
    assert "raw_preview" in details


EMPTY_RESUME = {"headline": "Engineer", "summary": "", "skills": ["Python"],
                "experience": [], "projects": [], "education": []}


def _completeness(content):
    data = content.model_dump()
    if not data.get("experience") and not data.get("projects"):
        return "no experience or project entries"
    return None


async def test_empty_content_triggers_retry():
    router = FakeRouter([EMPTY_RESUME, GOOD])
    content, _ = await generate_content(
        router, user_id="u1", task="resume", system="sys", prompt="write",
        schema=SCHEMA, model_cls=ResumeContent, semantic_check=_completeness,
    )
    assert router.calls == 2
    assert content.headline == "Backend Engineer"
    assert "ADDITIONAL PROBLEM" in router.prompts[1]


async def test_empty_content_twice_fails_with_reason():
    router = FakeRouter([EMPTY_RESUME])
    with pytest.raises(ValidationError) as exc:
        await generate_content(
            router, user_id="u1", task="resume", system="sys", prompt="write",
            schema=SCHEMA, model_cls=ResumeContent, semantic_check=_completeness,
        )
    assert "no experience" in exc.value.message
    assert router.calls == 2


async def test_truncated_reply_is_retried_with_shorter_instruction():
    router = FakeRouter([(GOOD, "length"), GOOD])
    content, _ = await generate_content(
        router, user_id="u1", task="resume", system="sys", prompt="write",
        schema=SCHEMA, model_cls=ResumeContent,
    )
    assert router.calls == 2
    assert "cut off" in router.prompts[1]
    assert content.headline == "Backend Engineer"


async def test_validation_errors_are_logged(client, auth, profile, mock_provider, monkeypatch, caplog):
    from tests import conftest

    payload = dict(conftest.RESUME_PAYLOAD)
    payload["skills"] = "Python, FastAPI"
    payload["experience"] = "not-a-list"
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    with caplog.at_level("WARNING", logger="gethired.errors"):
        response = await client.post("/api/v1/resumes/generate", headers=auth, json={
            "job_title": "Backend Engineer",
            "job_description": "Python, FastAPI, PostgreSQL. Ship backend services. " * 2})
    assert response.status_code == 422
    assert "api error" in caplog.text
    assert "did not match the expected structure" in caplog.text


SKELETON = {"headline": "", "summary": "", "skills": [],
            "experience": [{"title": "", "company": "", "dates": "", "bullets": [""]}],
            "projects": [{"name": "", "technologies": [], "bullets": [""]}], "education": []}


class RaisingRouter:
    """First call raises a parse-level ValidationError, second succeeds."""

    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = 0
        self.prompts = []

    async def run(self, user_id, task, build_request, **kwargs):
        request = build_request("fake-model")
        self.prompts.append(request.messages[-1].content)
        self.calls += 1
        if self.calls == 1:
            raise ValidationError("AI response is missing required fields: education")
        payload = self.payloads[0]
        return RouteResult(
            response=LLMResponse(text=json.dumps(payload), provider="fake", model="fake-model",
                                 structured=payload, finish_reason="stop"),
            provider_key="fake", model="fake-model", provider_name="Fake", fallback_used=False)


async def test_parse_failure_from_provider_is_retried():
    router = RaisingRouter([GOOD])
    content, _ = await generate_content(
        router, user_id="u1", task="resume", system="sys", prompt="write",
        schema=SCHEMA, model_cls=ResumeContent,
    )
    assert router.calls == 2
    assert content.headline == "Backend Engineer"
    assert "missing required fields" in router.prompts[1]


def test_blank_skeleton_is_detected_as_incomplete():
    from app.generation.resume_pipeline import _resume_completeness

    content = ResumeContent.model_validate(SKELETON)
    reason = _resume_completeness(content)
    assert reason and "no verifiable career information" in reason


async def test_blank_skeleton_is_retried_then_reported():
    from app.generation.resume_pipeline import _resume_completeness

    router = FakeRouter([SKELETON])
    with pytest.raises(ValidationError) as exc:
        await generate_content(
            router, user_id="u1", task="resume", system="sys", prompt="write",
            schema=SCHEMA, model_cls=ResumeContent, semantic_check=_resume_completeness,
        )
    assert router.calls == 2
    assert "no verifiable career information" in exc.value.message
    assert "Do not return empty strings" in router.prompts[1]
