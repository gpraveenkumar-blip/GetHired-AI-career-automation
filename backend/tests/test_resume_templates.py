"""Resume templates: selection, persistence and renderer consistency."""
from pathlib import Path
from types import SimpleNamespace

from docx import Document

from app.generation.fact_guard import verify_resume_content
from app.generation.renderers.resume_docx import render_resume_docx
from app.generation.renderers.resume_pdf import render_resume_pdf
from app.generation.renderers.templates import get_template, list_templates

JD = ("Backend Engineer at Northwind. Requirements: Python, FastAPI, PostgreSQL. "
      "Design and ship backend services. 2+ years of experience.")

CONTENT = {
    "headline": "Backend Engineer",
    "summary": "Builds FastAPI services.",
    "skills": ["Python", "FastAPI", "PostgreSQL"],
    "experience": [{"company": "Acme Corp", "title": "Software Engineer", "dates": "2022 - Present",
                    "bullets": ["Built FastAPI services handling 10k requests per day."]}],
    "projects": [{"name": "Career Automation API", "technologies": ["FastAPI"],
                  "bullets": ["Designed a provider-agnostic routing layer."]}],
    "education": [{"institution": "State University", "degree": "B.Tech Computer Science",
                   "dates": "2018 - 2022", "grade": "8.6 CGPA"}],
    "certifications": ["AWS Cloud Practitioner"],
    "achievements": [],
    "keywords_used": [],
}


def _profile():
    return SimpleNamespace(
        full_name="Test User", email="test@example.com", phone="+91 98765 43210",
        location="Bengaluru", linkedin=None, github=None, portfolio_url=None,
        social_links={}, headline="Backend Engineer", summary="Backend engineer.",
        technical_skills=["Python"], soft_skills=[], target_roles=[], achievements=[],
        projects=[], experiences=[], education=[], certifications=[],
    )


def test_template_catalogue_and_fallback():
    keys = [t["key"] for t in list_templates()]
    assert keys == ["classic", "compact", "modern", "academic", "technical", "elegant"]
    assert get_template("nonsense").key == "classic"
    assert get_template(None).key == "classic"


def test_renderers_honour_section_order(tmp_path):
    classic_docx = render_resume_docx(_profile(), CONTENT, tmp_path / "c.docx", get_template("classic"))
    modern_docx = render_resume_docx(_profile(), CONTENT, tmp_path / "m.docx", get_template("modern"))

    def headings(path):
        texts = [p.text.strip() for p in Document(str(path)).paragraphs]
        return [t for t in texts if t.isupper() and t]

    classic = headings(classic_docx)
    modern = headings(modern_docx)
    assert classic.index("TECHNICAL SKILLS") < classic.index("EXPERIENCE")
    assert modern.index("EXPERIENCE") < modern.index("TECHNICAL SKILLS")


def test_both_formats_render_for_every_template(tmp_path):
    for key in ("classic", "compact", "modern"):
        template = get_template(key)
        pdf = render_resume_pdf(_profile(), CONTENT, tmp_path / f"{key}.pdf", template)
        docx = render_resume_docx(_profile(), CONTENT, tmp_path / f"{key}.docx", template)
        assert Path(pdf).read_bytes().startswith(b"%PDF")
        assert Path(docx).read_bytes()[:2] == b"PK"


def test_fact_guard_normalises_units():
    profile = SimpleNamespace(
        technical_skills=["Python"], soft_skills=[],
        experiences=[SimpleNamespace(kind="work", company="Acme", title="Engineer", location=None,
                                     start_date="2022", end_date="Present", is_current=True,
                                     description=None, highlights=["Handled 10k requests per day."],
                                     technologies=["Python"])],
        projects=[],
        headline="Engineer", summary="Handled 10k requests per day.", achievements=[],
        education=[], certifications=[], full_name="T", email=None, phone=None, location=None,
        linkedin=None, github=None, portfolio_url=None, social_links={},
        experience_level="experienced", target_roles=[],
    )
    content = {"experience": [{"company": "Acme", "title": "Engineer",
                               "bullets": ["Handled 10,000 requests per day.",
                                           "Cut cost by 999% for 42 clients."]}],
               "projects": [], "skills": ["Python"], "achievements": []}
    cleaned, issues = verify_resume_content(content, profile)
    bullets = cleaned["experience"][0]["bullets"]
    assert "Handled 10,000 requests per day." in bullets      # 10k == 10,000
    assert not any("999" in b for b in bullets)
    assert issues and "999" in issues[0]


async def test_templates_endpoint(client, auth):
    response = await client.get("/api/v1/resumes/templates", headers=auth)
    assert response.status_code == 200
    assert [t["key"] for t in response.json()] == [
        "classic", "compact", "modern", "academic", "technical", "elegant"]


async def test_generate_with_explicit_template(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD, "template": "compact"})
    assert response.status_code == 201, response.text
    assert response.json()["content"]["template"] == "compact"


async def test_unknown_template_rejected(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD, "template": "fancy"})
    assert response.status_code == 422
    assert "Unknown resume template" in response.json()["error"]["message"]


async def test_pinned_template_is_used_by_default(client, auth, profile, mock_provider):
    pinned = await client.put("/api/v1/settings/resume-template", headers=auth, json={"template": "modern"})
    assert pinned.status_code == 200
    assert pinned.json()["template"]["key"] == "modern"

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.json()["content"]["template"] == "modern"

    bad = await client.put("/api/v1/settings/resume-template", headers=auth, json={"template": "nope"})
    assert bad.status_code == 422
