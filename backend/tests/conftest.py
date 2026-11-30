"""Test harness: isolated SQLite database, ASGI client, and a deterministic mock provider.

Every test runs against the real FastAPI app, the real SQLAlchemy models and the
real provider plumbing. Only the network call to a model is mocked.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

TEST_STORAGE = tempfile.mkdtemp(prefix="gethired-test-")
TEST_DB = Path(tempfile.mkdtemp(prefix="gethired-db-")) / "test.db"

os.environ.update({
    "ENV": "test",
    "SECRET_KEY": "test-secret-key-not-for-production",
    "ENCRYPTION_KEY": base64.urlsafe_b64encode(b"0" * 32).decode(),
    "DATABASE_URL": f"sqlite+aiosqlite:///{TEST_DB}",
    "STORAGE_DIR": TEST_STORAGE,
    "TASK_MODE": "eager",
    "RATE_LIMIT_REQUESTS": "10000",
    "ALLOW_LOCAL_PROVIDERS": "true",
    "ALLOW_PRIVATE_NETWORK_PROVIDERS": "true",
    "ACCESS_TOKEN_EXPIRE_MINUTES": "60",
    "BCRYPT_ROUNDS": "4",
})

import httpx  # noqa: E402
from httpx import ASGITransport  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_engine, get_session_factory  # noqa: E402
from app.llm.base import BaseProvider  # noqa: E402
from app.llm.interfaces import (  # noqa: E402
    ConnectionResult,
    LLMRequest,
    LLMResponse,
    ModelInfo,
    ProviderCapabilities,
    Usage,
)
from app.llm.registry import ProviderSpec, register_provider  # noqa: E402
from app.main import app  # noqa: E402


# --------------------------------------------------------------------------
# Mock provider used for deterministic generation tests
# --------------------------------------------------------------------------
RESUME_PAYLOAD: Dict[str, Any] = {
    "headline": "Backend Engineer — Python, FastAPI, PostgreSQL",
    "summary": "Backend engineer with production experience building FastAPI services and "
               "data pipelines. Ships tested, observable systems.",
    "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "experience": [
        {"company": "Acme Corp", "title": "Software Engineer", "dates": "2022 - Present",
         "bullets": ["Built FastAPI services handling 10k requests per day.",
                     "Reduced p95 latency by caching in Redis."]},
    ],
    "projects": [
        {"name": "Career Automation API", "technologies": ["FastAPI", "PostgreSQL"],
         "bullets": ["Designed a provider-agnostic LLM routing layer with fallbacks."]},
    ],
    "education": [{"institution": "State University", "degree": "B.Tech Computer Science",
                   "dates": "2018 - 2022", "grade": "8.6 CGPA"}],
    "certifications": ["AWS Cloud Practitioner"],
    "achievements": [],
    "keywords_used": ["Python", "FastAPI"],
}

COVER_LETTER_PAYLOAD: Dict[str, Any] = {
    "greeting": "Dear Hiring Manager,",
    "paragraphs": [
        "I am applying for the Backend Engineer role at Northwind. At Acme Corp I built FastAPI "
        "services handling 10k requests per day.",
        "My work on a provider-agnostic LLM routing layer maps directly to your platform needs.",
        "I would welcome the chance to discuss how I can help your team.",
    ],
    "closing": "Sincerely,",
    "signature": "Test User",
}

PORTFOLIO_PAYLOAD: Dict[str, Any] = {
    "hero_headline": "Backend engineer building reliable APIs",
    "hero_subheadline": "Python, FastAPI and data pipelines in production.",
    "about": "Backend engineer focused on API design, testing and observability.",
    "skills": ["Python", "FastAPI", "PostgreSQL"],
    "project_summaries": [
        {"name": "Career Automation API", "summary": "Provider-agnostic LLM routing service.",
         "technologies": ["FastAPI"]},
    ],
    "seo_title": "Test User — Backend Engineer",
    "seo_description": "Backend engineer portfolio.",
}

JOB_ANALYSIS_PAYLOAD: Dict[str, Any] = {
    "role_summary": "Backend engineer building FastAPI services.",
    "required_skills": ["Python", "FastAPI", "PostgreSQL"],
    "preferred_skills": ["Docker"],
    "responsibilities": ["Design and ship backend services", "Own service reliability"],
    "experience_requirements": "2+ years of experience",
    "keywords": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "seniority": "mid",
    "education_requirements": None,
}

EXTRACTION_PAYLOAD: Dict[str, Any] = {
    "full_name": "Test User",
    "email": "test.user@example.com",
    "phone": "+91 98765 43210",
    "location": "Bengaluru, India",
    "linkedin": None,
    "github": None,
    "portfolio_url": None,
    "headline": "Backend Engineer",
    "summary": "Backend engineer with FastAPI experience.",
    "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "soft_skills": [],
    "education": [{"institution": "State University", "degree": "B.Tech Computer Science",
                   "start_date": "2018", "end_date": "2022", "grade": "8.6 CGPA"}],
    "experiences": [{"kind": "work", "company": "Acme Corp", "title": "Software Engineer",
                     "start_date": "2022", "end_date": "Present", "is_current": True,
                     "highlights": ["Built FastAPI services"], "technologies": ["Python"]}],
    "projects": [{"name": "Career Automation API", "description": "LLM routing service",
                  "highlights": [], "technologies": ["FastAPI"]}],
    "certifications": [{"name": "AWS Cloud Practitioner"}],
    "achievements": [],
    "target_roles": ["Backend Engineer"],
    "experience_level": "experienced",
}


def _payload_for(request: LLMRequest) -> Dict[str, Any]:
    """Route the canned payload by the system prompt of the module under test.

    The schema never reaches the message list (it travels in request metadata),
    and user prompts repeat words like "resume document", so the system prompt
    is the only reliable discriminator.
    """
    system = next((m.content for m in request.messages if m.role == "system"), "")
    full = " ".join(m.content for m in request.messages).lower()
    text = (system or full).lower()

    if "resume-writing engine" in text or "analyse job descriptions" in text:
        return JOB_ANALYSIS_PAYLOAD if "analyse job descriptions" in text else RESUME_PAYLOAD
    if "cover letters" in text or "cover letter" in text:
        return COVER_LETTER_PAYLOAD
    if "portfolio website" in text or "portfolio" in text:
        return PORTFOLIO_PAYLOAD
    if "extract structured data from resumes" in text or "extract" in text:
        return EXTRACTION_PAYLOAD
    if "job-application email" in text or "email template" in text:
        payload = dict(EMAIL_PAYLOAD)
        if "follow-up" in full or "follow_up" in full:
            payload["subject"] = "Follow-Up: Interview for Generative AI Engineer at Digitals AI"
            payload["body"] = ("Dear Priya Sharma,\n\nThank you for the interview for the Generative AI "
                               "Engineer role at Digitals AI. I remain very interested.\n\nWarm regards,")
        return payload
    if "resume" in text:
        return RESUME_PAYLOAD
    return JOB_ANALYSIS_PAYLOAD


EMAIL_PAYLOAD = {
    "subject": "Application for Backend Engineer at Northwind",
    "body": ("Dear Hiring Manager,\n\nI am writing to apply for the Backend Engineer role at Northwind. "
             "My work on FastAPI services and provider-agnostic routing maps directly to your platform.\n\n"
             "Warm regards,\nG Praveen Kumar"),
}


class MockProvider(BaseProvider):
    provider_key = "mock"
    label = "Mock Provider"
    default_base_url = "http://localhost:9999"
    default_model = "mock-1"
    default_models = ["mock-1", "mock-2"]
    requires_api_key = False
    is_local = True
    category = "local"

    fail_with: str | None = None
    calls: List[LLMRequest] = []

    async def generate(self, request: LLMRequest) -> LLMResponse:
        from app.core.errors import ProviderAuthError, ProviderTimeoutError

        MockProvider.calls.append(request)
        if MockProvider.fail_with == "auth":
            raise ProviderAuthError("Mock provider rejected the credential")
        if MockProvider.fail_with == "timeout":
            raise ProviderTimeoutError("Mock provider timed out")
        payload = _payload_for(request)
        return LLMResponse(
            text=json.dumps(payload), provider=self.provider_key,
            model=request.model or "mock-1", usage=Usage(prompt_tokens=100, completion_tokens=200,
                                                         total_tokens=300),
            finish_reason="stop", latency_ms=5, structured=payload,
        )

    async def list_models(self) -> List[ModelInfo]:
        return [ModelInfo(id="mock-1", display_name="Mock One", context_window=32000),
                ModelInfo(id="mock-2", display_name="Mock Two")]

    async def get_capabilities(self, model=None) -> ProviderCapabilities:
        return ProviderCapabilities(structured_output=True, json_schema=True, streaming=True,
                                    tool_calling=True, vision=False, model_listing=True,
                                    max_context_tokens=32000)

    async def validate_connection(self) -> ConnectionResult:
        return ConnectionResult(ok=True, provider=self.provider_key, message="Mock provider ready",
                                latency_ms=3, models_count=2)


register_provider(ProviderSpec(
    key="mock", label="Mock Provider", adapter=MockProvider, category="local",
    default_base_url="http://localhost:9999", requires_api_key=False, is_local=True,
    description="Deterministic provider for tests", default_models=["mock-1", "mock-2"],
))


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------
_SCHEMA_READY = False


@pytest.fixture(autouse=True)
async def database():
    """Create the schema once per run, then clear rows between tests.

    Clearing rows keeps each test isolated without paying DDL costs 80+ times.
    """
    global _SCHEMA_READY
    engine = get_engine()
    if not _SCHEMA_READY:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        _SCHEMA_READY = True
    yield
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
    MockProvider.fail_with = None
    MockProvider.calls.clear()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


@pytest.fixture
async def session():
    factory = get_session_factory()
    async with factory() as s:
        yield s


@pytest.fixture
async def user_token(client) -> str:
    response = await client.post("/api/v1/auth/register", json={
        "email": "candidate@example.com", "password": "strongpassword123", "full_name": "Test User",
    })
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.fixture
def auth(user_token) -> Dict[str, str]:
    return {"Authorization": f"Bearer {user_token}"}


@pytest.fixture
async def second_auth(client) -> Dict[str, str]:
    response = await client.post("/api/v1/auth/register", json={
        "email": "other@example.com", "password": "strongpassword123", "full_name": "Other User",
    })
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
async def mock_provider(client, auth) -> Dict[str, Any]:
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "mock", "name": "Test Mock", "is_default": True,
    })
    assert response.status_code == 201, response.text
    return response.json()


SAMPLE_PROFILE = {
    "full_name": "Test User",
    "email": "test.user@example.com",
    "phone": "+91 98765 43210",
    "location": "Bengaluru, India",
    "headline": "Backend Engineer",
    "summary": "Backend engineer building FastAPI services and data pipelines.",
    "technical_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
    "soft_skills": ["Communication"],
    "target_roles": ["Backend Engineer"],
    "experience_level": "experienced",
    "education": [{"institution": "State University", "degree": "B.Tech Computer Science",
                   "start_date": "2018", "end_date": "2022", "grade": "8.6 CGPA"}],
    "experiences": [{"kind": "work", "company": "Acme Corp", "title": "Software Engineer",
                     "start_date": "2022", "end_date": "Present", "is_current": True,
                     "highlights": ["Built FastAPI services handling 10k requests per day",
                                    "Reduced p95 latency by caching in Redis"],
                     "technologies": ["Python", "FastAPI", "Redis"]}],
    "projects": [{"name": "Career Automation API",
                  "description": "Provider-agnostic LLM routing service",
                  "highlights": ["Designed a provider-agnostic LLM routing layer with fallbacks"],
                  "technologies": ["FastAPI", "PostgreSQL"]}],
    "certifications": [{"name": "AWS Cloud Practitioner", "issuer": "Amazon"}],
}


@pytest.fixture
async def profile(client, auth) -> Dict[str, Any]:
    response = await client.post("/api/v1/profile", headers=auth, json=SAMPLE_PROFILE)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def resume_text() -> str:
    return (
        "Test User\n"
        "test.user@example.com | +91 98765 43210 | Bengaluru\n"
        "Backend Engineer\n\n"
        "SUMMARY\nBackend engineer building FastAPI services and data pipelines.\n\n"
        "TECHNICAL SKILLS\nPython, FastAPI, PostgreSQL, Docker, Redis\n\n"
        "EXPERIENCE\n"
        "Software Engineer | Acme Corp | 2022 - Present\n"
        "- Built FastAPI services handling 10k requests per day\n"
        "- Reduced p95 latency by caching in Redis\n\n"
        "EDUCATION\n"
        "B.Tech Computer Science | State University | 2018 - 2022 | 8.6 CGPA\n\n"
        "PROJECTS\n"
        "Career Automation API\n"
        "- Designed a provider-agnostic LLM routing layer with fallbacks\n"
        "Technologies: FastAPI, PostgreSQL\n\n"
        "CERTIFICATIONS\n"
        "AWS Cloud Practitioner | Amazon\n"
    )
