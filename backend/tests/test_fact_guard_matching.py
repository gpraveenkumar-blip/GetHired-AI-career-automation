"""Fact guard: abbreviation-aware skills and project-name restoration."""
from types import SimpleNamespace

from app.generation.fact_guard import verify_resume_content


def _experience(company="Acme Corp", title="Engineer", highlights=None):
    return SimpleNamespace(kind="work", company=company, title=title, location=None,
                           start_date="2022", end_date="Present", is_current=True,
                           description=None, highlights=highlights or ["Built FastAPI services"],
                           technologies=["Python"])


def _project(name, description="", highlights=None, technologies=None):
    return SimpleNamespace(name=name, description=description, highlights=highlights or [],
                           technologies=technologies or [], link=None,
                           start_date=None, end_date=None)


def _profile(**overrides):
    base = dict(
        full_name="Test User", email="t@example.com", phone=None, location=None,
        linkedin=None, github=None, portfolio_url=None, social_links={},
        headline="Engineer", summary="Builds RAG systems.", technical_skills=["Python", "LLMs", "NLP"],
        soft_skills=[], achievements=[], target_roles=[], experience_level="experienced",
        education=[], certifications=[], experiences=[_experience()],
        projects=[_project("Nexora AI — Grounded RAG & Agentic Knowledge Copilot",
                           description="RAG pipeline for PDF Q&A with page citations and guardrails",
                           highlights=["Hybrid retrieval with FAISS and BM25"],
                           technologies=["FAISS", "BM25", "LangGraph"])],
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _content(**overrides):
    base = dict(experience=[], projects=[], skills=[], achievements=[], headline="", summary="")
    base.update(overrides)
    return base


def test_expanded_abbreviations_are_accepted():
    content = _content(skills=["Large Language Models", "Natural Language Processing", "Python"])
    cleaned, issues = verify_resume_content(content, _profile())
    # Accepted, and rewritten to the candidate's own spelling from the profile.
    assert cleaned["skills"] == ["LLMs", "NLP", "Python"]
    assert not any("skill" in i for i in issues)


def test_genuinely_missing_skill_is_removed():
    content = _content(skills=["MLOps", "Python"])
    cleaned, issues = verify_resume_content(content, _profile())
    assert cleaned["skills"] == ["Python"]
    assert any("MLOps" in i for i in issues)


def test_paraphrased_project_name_is_restored():
    content = _content(projects=[{
        "name": "RAG-Based Question Answering System",
        "technologies": ["FAISS"],
        "bullets": ["Built a RAG pipeline for PDF Q&A with page citations."],
    }])
    cleaned, issues = verify_resume_content(content, _profile())
    assert cleaned["projects"][0]["name"] == "Nexora AI — Grounded RAG & Agentic Knowledge Copilot"
    assert cleaned["projects"][0]["bullets"]
    assert any("Restored" in i for i in issues)


def test_invented_project_is_still_removed():
    content = _content(projects=[{
        "name": "Blockchain Supply Chain Tracker",
        "technologies": ["Solidity"],
        "bullets": ["Deployed smart contracts for logistics."],
    }])
    cleaned, issues = verify_resume_content(content, _profile())
    assert cleaned["projects"] == []
    assert any("Blockchain" in i for i in issues)


def test_invented_employer_is_still_removed():
    content = _content(experience=[{"company": "Tech Corp", "title": "ML Engineer",
                                    "dates": "2023", "bullets": ["Trained models."]}])
    cleaned, issues = verify_resume_content(content, _profile())
    assert cleaned["experience"] == []
    assert any("Tech Corp" in i for i in issues)


def test_real_employer_survives():
    content = _content(experience=[{"company": "Acme Corp", "title": "Engineer",
                                    "dates": "2022 - Present",
                                    "bullets": ["Built FastAPI services."]}])
    cleaned, issues = verify_resume_content(content, _profile())
    assert cleaned["experience"][0]["company"] == "Acme Corp"


def _edu(institution, degree="B.Tech"):
    return SimpleNamespace(institution=institution, degree=degree, field_of_study=None,
                           start_date="2018", end_date="2022", grade="8.1", location=None,
                           details=None)


def test_invented_education_is_removed():
    profile = _profile(education=[_edu("CSI Wesley Institute of Technology and Sciences")])
    content = _content(education=[{"institution": "State University", "degree": "Bachelor of Science",
                                   "dates": "2015-2019", "grade": None}])
    cleaned, issues = verify_resume_content(content, profile)
    # The invented entry never survives; the profile's real one is used instead.
    assert [e["institution"] for e in cleaned["education"]] == [
        "CSI Wesley Institute of Technology and Sciences"]
    assert any("State University" in i for i in issues)


def test_real_education_survives():
    profile = _profile(education=[_edu("CSI Wesley Institute of Technology and Sciences")])
    content = _content(education=[{"institution": "CSI Wesley Institute of Technology and Sciences",
                                   "degree": "B.Tech CSE", "dates": "2018 - 2022", "grade": "8.10"}])
    cleaned, issues = verify_resume_content(content, profile)
    # Degree, dates and grade are restored from the profile, not from the model.
    assert cleaned["education"][0]["institution"] == "CSI Wesley Institute of Technology and Sciences"
    assert cleaned["education"][0]["grade"] == "8.1"
    assert not any("Removed education" in i for i in issues)


def test_education_removed_when_profile_has_none():
    profile = _profile(education=[])
    content = _content(education=[{"institution": "State University", "degree": "B.Sc"}])
    cleaned, issues = verify_resume_content(content, profile)
    assert cleaned["education"] == []
    assert any("State University" in i for i in issues)


def test_certifications_are_verified():
    profile = _profile(certifications=[SimpleNamespace(name="AWS Cloud Practitioner",
                                                       issuer="Amazon", issue_date="2024",
                                                       credential_id=None, link=None)])
    content = _content(certifications=["AWS Cloud Practitioner", "Google Data Analytics Certificate"])
    cleaned, issues = verify_resume_content(content, profile)
    assert cleaned["certifications"] == ["AWS Cloud Practitioner"]
    assert any("Google Data Analytics" in i for i in issues)


def test_project_link_is_rendered(tmp_path):
    import pymupdf

    from app.generation.renderers.resume_pdf import render_resume_pdf
    from app.generation.renderers.templates import get_template

    profile = _profile()
    profile.email = "t@example.com"
    profile.phone = None
    profile.location = None
    content = {
        "headline": "Engineer", "summary": "Builds RAG systems.",
        "skills": ["Python"],
        "experience": [],
        "projects": [{"name": "Nexora AI", "technologies": ["FAISS"],
                      "link": "github.com/gpraveenkumar-blip/Nexora-AI",
                      "bullets": ["Built a RAG pipeline."]}],
        "education": [], "certifications": [], "achievements": [],
    }
    out = render_resume_pdf(profile, content, tmp_path / "r.pdf", get_template("classic"))
    text = pymupdf.open(str(out))[0].get_text()
    assert "github.com/gpraveenkumar-blip/Nexora-AI" in text
