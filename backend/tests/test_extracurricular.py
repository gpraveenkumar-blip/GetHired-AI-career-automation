"""Extracurricular section: profile field, guard verification, rendering, templates."""
import pymupdf
import pytest

from tests.conftest import SAMPLE_PROFILE


async def test_profile_stores_extracurricular(client, auth):
    payload = dict(SAMPLE_PROFILE)
    payload["extracurricular"] = ["Captained the college Kabaddi team to four championship wins",
                                  "Volunteered at a district-level tech fest"]
    created = await client.post("/api/v1/profile", headers=auth, json=payload)
    assert created.status_code == 201, created.text
    assert len(created.json()["extracurricular"]) == 2

    fetched = (await client.get("/api/v1/profile", headers=auth)).json()
    assert "Kabaddi" in fetched["extracurricular"][0]


async def test_extracurricular_is_rendered_in_the_pdf(client, auth, mock_provider, monkeypatch):
    from tests import conftest

    payload = dict(SAMPLE_PROFILE)
    payload["extracurricular"] = ["Captained the college Kabaddi team to four championship wins"]
    await client.post("/api/v1/profile", headers=auth, json=payload)

    resume_payload = dict(conftest.RESUME_PAYLOAD)
    resume_payload["extracurricular"] = ["Captained the college Kabaddi team to four championship wins"]
    monkeypatch.setattr(conftest, "_payload_for", lambda request: resume_payload)

    created = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer",
        "job_description": "Python, FastAPI, PostgreSQL. Ship backend services. " * 2})
    assert created.status_code == 201, created.text
    assert created.json()["content"]["extracurricular"]

    pdf = await client.get(f"/api/v1/resumes/{created.json()['id']}/download?format=pdf",
                           headers=auth)
    text = pymupdf.open(stream=pdf.content, filetype="pdf")[0].get_text()
    assert "EXTRACURRICULAR ACTIVITIES" in text.upper()
    assert "Kabaddi" in text


def test_guard_drops_invented_extracurricular():
    from types import SimpleNamespace

    from app.generation.fact_guard import verify_resume_content

    profile = SimpleNamespace(
        technical_skills=[], soft_skills=[], achievements=[], extracurricular=["Kabaddi captaincy"],
        experiences=[], projects=[], education=[], certifications=[], headline="", summary="",
        full_name="T", email=None, phone=None, location=None, linkedin=None, github=None,
        portfolio_url=None, social_links={}, target_roles=[], experience_level="fresher",
    )
    content = {"experience": [], "projects": [], "skills": [], "achievements": [],
               "extracurricular": ["Kabaddi captaincy", "Won a national singing competition"]}
    cleaned, issues = verify_resume_content(content, profile)
    assert cleaned["extracurricular"] == ["Kabaddi captaincy"]
    assert any("singing" in i for i in issues)


async def test_six_templates_are_available(client, auth):
    response = await client.get("/api/v1/resumes/templates", headers=auth)
    assert response.status_code == 200
    keys = [t["key"] for t in response.json()]
    assert keys == ["classic", "compact", "modern", "academic", "technical", "elegant"]


@pytest.mark.parametrize("template", ["academic", "technical", "elegant"])
async def test_new_templates_generate(client, auth, profile, mock_provider, template):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "template": template,
        "job_description": "Python, FastAPI, PostgreSQL. Ship backend services. " * 2})
    assert response.status_code == 201, response.text
    assert response.json()["content"]["template"] == template
    pdf = await client.get(f"/api/v1/resumes/{response.json()['id']}/download?format=pdf",
                           headers=auth)
    assert pdf.content.startswith(b"%PDF")
