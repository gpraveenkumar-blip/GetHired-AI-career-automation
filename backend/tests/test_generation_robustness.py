"""Sloppy free-model output must degrade gracefully, never 500."""
import pytest

from app.schemas.generation import CoverLetterContent, ResumeContent

JD = ("Backend Engineer at Northwind. Requirements: Python, FastAPI, PostgreSQL. "
      "Design and ship backend services. 2+ years of experience.")


def test_resume_content_tolerates_nulls():
    model = ResumeContent.model_validate({
        "headline": None, "summary": None, "skills": None,
        "experience": [{"company": None, "title": "Engineer", "dates": None,
                        "bullets": [None, "  ", "Built FastAPI services"]}],
        "projects": None, "education": None, "certifications": None, "keywords_used": None,
    })
    assert model.headline == ""
    assert model.summary == ""
    assert model.skills == []
    assert model.experience[0].company == ""
    assert model.experience[0].bullets == ["Built FastAPI services"]


def test_cover_letter_tolerates_nulls():
    model = CoverLetterContent.model_validate({"greeting": None, "paragraphs": None,
                                               "closing": None, "signature": None})
    assert model.greeting == ""
    assert model.paragraphs == []


async def test_null_headline_falls_back_to_profile(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(conftest.RESUME_PAYLOAD)
    payload["headline"] = None
    payload["summary"] = None
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 201, response.text
    content = response.json()["content"]
    assert content["headline"] == "Backend Engineer"      # from the profile
    assert content["summary"].startswith("Backend engineer building FastAPI")


async def test_wrong_shape_returns_422_not_500(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(conftest.RESUME_PAYLOAD)
    payload["skills"] = "Python, FastAPI"          # string instead of a list
    payload["experience"] = "not-a-list"
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert "did not match the expected structure" in body["message"]


async def test_cover_letter_null_greeting_gets_default(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(conftest.COVER_LETTER_PAYLOAD)
    payload["greeting"] = None
    payload["closing"] = None
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    response = await client.post("/api/v1/cover-letters/generate", headers=auth, json={
        "company": "Northwind", "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 201, response.text
    assert response.json()["body"].startswith("Dear Hiring Manager,")


def test_cover_letter_fact_guard_handles_numbers():
    """Regression: _numbers() returns floats, which used to crash the join."""
    from types import SimpleNamespace

    from app.generation.fact_guard import verify_cover_letter

    profile = SimpleNamespace(
        headline="Engineer", summary="Built services handling 10k requests per day.",
        technical_skills=["Python"], soft_skills=[], achievements=[],
        experiences=[], projects=[], education=[], certifications=[],
        target_roles=[], experience_level="experienced", full_name="T",
        email=None, phone=None, location=None, linkedin=None, github=None,
        portfolio_url=None, social_links={},
    )
    content = {"greeting": "Dear Hiring Manager,",
               "paragraphs": ["At Acme I cut cost by 42% for Northwind.",
                              "I build FastAPI services and would welcome a conversation."],
               "closing": "Sincerely,", "signature": "T"}

    issues = verify_cover_letter(content, profile, "Northwind", "Backend Engineer")
    assert isinstance(issues, list)
    assert all(isinstance(i, str) for i in issues)
    assert any("42" in i for i in issues)


async def test_cover_letter_with_unlisted_figure_still_generates(client, auth, profile,
                                                                 mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(conftest.COVER_LETTER_PAYLOAD)
    payload["paragraphs"] = [
        "I am applying for the Backend Engineer role at Northwind and cut cost by 42%.",
        "My work on a provider-agnostic routing layer maps directly to your platform needs.",
    ]
    monkeypatch.setattr(conftest, "_payload_for", lambda request: payload)

    response = await client.post("/api/v1/cover-letters/generate", headers=auth, json={
        "company": "Northwind", "job_title": "Backend Engineer",
        "job_description": JD})
    assert response.status_code == 201, response.text
    # The letter is still produced; the figure is reported as a warning, not a crash.
    assert "42%" in response.json()["body"]
