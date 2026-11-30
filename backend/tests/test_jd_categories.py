"""Module 3: requirements categorised into mandatory, preferred, technical, soft, education, experience."""
JD = """Generative AI Engineer at Digitals AI.
Requirements:
- Strong Python and FastAPI experience
- 2+ years building LLM applications
- Bachelor's degree in Computer Science
- Excellent communication and teamwork skills
Preferred:
- Kubernetes and Docker exposure
- LangGraph experience is a plus
Responsibilities:
- Build and ship LLM features
"""


def test_heuristic_categorises_each_bucket():
    from app.document_processing.job_parser import heuristic_job_analysis

    analysis = heuristic_job_analysis(JD, "Generative AI Engineer", "Digitals AI")
    mandatory = " ".join(analysis["mandatory_requirements"]).lower()
    preferred = " ".join(analysis["preferred_requirements"]).lower()

    assert "python" in mandatory
    assert "kubernetes" not in mandatory          # it belongs to the preferred section
    assert "kubernetes" in preferred
    assert "langgraph" in preferred
    assert "python" in analysis["technical_skills"]
    assert {"communication", "teamwork"} <= set(analysis["soft_skills"])
    assert any("bachelor" in line.lower() for line in analysis["education"])
    assert any("2+ years" in line for line in analysis["experience"])


async def test_analysis_endpoint_returns_categories(client, auth, mock_provider, monkeypatch):
    from tests import conftest

    monkeypatch.setitem(conftest.JOB_ANALYSIS_PAYLOAD, "mandatory_requirements",
                        ["Python", "FastAPI", "2+ years experience"])
    monkeypatch.setitem(conftest.JOB_ANALYSIS_PAYLOAD, "preferred_requirements", ["Kubernetes"])
    monkeypatch.setitem(conftest.JOB_ANALYSIS_PAYLOAD, "soft_skills", ["communication"])

    response = await client.post("/api/v1/jobs/analyze", headers=auth, json={
        "job_title": "Generative AI Engineer", "company": "Digitals AI",
        "description": JD, "save": False})
    assert response.status_code == 200, response.text
    analysis = response.json()["analysis"]

    assert "mandatory_requirements" in analysis
    assert "preferred_requirements" in analysis
    assert "soft_skills" in analysis
    assert "education" in analysis
    assert "experience" in analysis


async def test_categories_survive_a_saved_job(client, auth, mock_provider):
    created = (await client.post("/api/v1/jobs/analyze", headers=auth, json={
        "job_title": "Generative AI Engineer", "company": "Digitals AI", "description": JD})).json()
    stored = (await client.get(f"/api/v1/jobs/{created['job_description_id']}", headers=auth)).json()
    assert stored["analysis"]["mandatory_requirements"] is not None
    assert isinstance(stored["analysis"]["technical_skills"], list)
