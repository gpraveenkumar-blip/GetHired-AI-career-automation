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
