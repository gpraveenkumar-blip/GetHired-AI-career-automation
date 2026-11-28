import pytest


JD = (
    "We are hiring a Backend Engineer at Northwind. Requirements: Python, FastAPI, PostgreSQL, "
    "Docker. Responsibilities: design and ship backend services, own reliability. 2+ years experience."
)


async def test_resume_generation_with_mock_provider(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "company": "Northwind", "job_description": JD,
        "role_type": "software_engineer"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["provider_key"] == "mock"
    assert body["content"]["summary"]
    assert body["content"]["experience"]
    assert body["status"] == "completed"

    pdf = await client.get(f"/api/v1/resumes/{body['id']}/download?format=pdf", headers=auth)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    docx = await client.get(f"/api/v1/resumes/{body['id']}/download?format=docx", headers=auth)
    assert docx.status_code == 200
    assert docx.content[:2] == b"PK"


async def test_resume_requires_provider(client, auth, profile):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "no_provider_configured"


async def test_resume_requires_profile(client, auth, mock_provider):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 404


async def test_fact_guard_removes_unsupported_numbers(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    bad = dict(conftest.RESUME_PAYLOAD)
    bad["experience"] = [{"company": "Acme Corp", "title": "Software Engineer", "dates": "2022 - Present",
                          "bullets": ["Increased revenue by 240% for 500 clients."]}]
    monkeypatch.setattr(conftest, "_payload_for", lambda request: bad)

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 201, response.text
    content = response.json()["content"]
    bullets = [b for role in content["experience"] for b in role["bullets"]]
    assert not any("240" in b for b in bullets)
    assert content["validation"]["removed_items"]


async def test_cover_letter_generation_and_download(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/cover-letters/generate", headers=auth, json={
        "company": "Northwind", "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 201, response.text
    body = response.json()
    assert "Northwind" in body["body"]
    assert body["company"] == "Northwind"

    pdf = await client.get(f"/api/v1/cover-letters/{body['id']}/download?format=pdf", headers=auth)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


async def test_cover_letter_needs_job_description(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/cover-letters/generate", headers=auth, json={
        "company": "Northwind", "job_title": "Backend Engineer"})
    assert response.status_code == 422


async def test_portfolio_generation_preview_and_zip(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/portfolios/generate", headers=auth, json={"template": "modern"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["template"] == "modern"
    assert body["content"]["hero_headline"]

    preview = await client.get(f"/api/v1/portfolios/{body['id']}/preview", headers=auth)
    assert preview.status_code == 200
    assert "text/html" in preview.headers["content-type"]
    assert "<!DOCTYPE html>" in preview.text
    assert "Career Automation API" in preview.text

    bundle = await client.get(f"/api/v1/portfolios/{body['id']}/download", headers=auth)
    assert bundle.status_code == 200
    assert bundle.content[:2] == b"PK"


async def test_generation_history_recorded(client, auth, profile, mock_provider):
    await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    history = await client.get("/api/v1/history", headers=auth)
    assert history.status_code == 200
    assert history.json()["total"] >= 1
    assert history.json()["items"][0]["asset_type"] == "resume"


async def test_resume_list_and_delete(client, auth, profile, mock_provider):
    created = (await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})).json()
    listing = await client.get("/api/v1/resumes", headers=auth)
    assert listing.json()["total"] == 1
    assert (await client.delete(f"/api/v1/resumes/{created['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"/api/v1/resumes/{created['id']}", headers=auth)).status_code == 404
