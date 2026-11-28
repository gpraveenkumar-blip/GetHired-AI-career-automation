JD = (
    "Senior Backend Engineer at Northwind.\n"
    "Requirements:\n"
    "- 4+ years of experience with Python and FastAPI\n"
    "- Strong PostgreSQL and Docker skills\n"
    "- Kubernetes is a nice to have\n"
    "Responsibilities:\n"
    "- Design and ship backend services\n"
    "- Own reliability and observability\n"
)


async def test_job_analysis(client, auth, mock_provider):
    response = await client.post("/api/v1/jobs/analyze", headers=auth, json={
        "job_title": "Senior Backend Engineer", "company": "Northwind", "description": JD})
    assert response.status_code == 200, response.text
    body = response.json()
    analysis = body["analysis"]
    assert "Python" in analysis["required_skills"]
    assert analysis["keywords"]
    assert body["job_description_id"]


async def test_job_analysis_without_provider_uses_deterministic_parser(client, auth):
    response = await client.post("/api/v1/jobs/analyze", headers=auth, json={
        "job_title": "Backend Engineer", "description": JD, "save": False})
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "heuristic"
    assert "python" in [s.lower() for s in body["analysis"]["required_skills"]]


async def test_job_match(client, auth, profile, mock_provider):
    created = (await client.post("/api/v1/jobs/analyze", headers=auth, json={
        "job_title": "Senior Backend Engineer", "company": "Northwind", "description": JD})).json()

    match = await client.post("/api/v1/jobs/match", headers=auth,
                              json={"job_description_id": created["job_description_id"]})
    assert match.status_code == 200, match.text
    body = match.json()
    assert 0 <= body["match_score"] <= 100
    assert body["match_score"] > 0
    assert "Python" in body["matched_skills"]
    assert isinstance(body["missing_skills"], list)
    assert "ATS" in body["disclaimer"]
    assert body["recommendations"]


async def test_job_match_requires_description(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/jobs/match", headers=auth, json={})
    assert response.status_code == 422


class _Stub:
    """Minimal profile object for a pure matching unit test."""

    def __init__(self):
        from types import SimpleNamespace

        self.headline = "Backend Engineer"
        self.summary = "Python and FastAPI services."
        self.technical_skills = ["Python", "FastAPI", "PostgreSQL"]
        self.soft_skills = []
        self.achievements = []
        self.experiences = [SimpleNamespace(title="Engineer", company="Acme", description="",
                                           highlights=["Built APIs"], technologies=["Python"])]
        self.projects = [SimpleNamespace(name="Career API", description="LLM routing",
                                         technologies=["FastAPI"], highlights=[], link=None)]
        self.education = []
        self.certifications = []


def test_matching_reports_gaps_and_is_bounded():
    from app.generation.matching import match_profile_to_job

    result = match_profile_to_job(_Stub(), {
        "required_skills": ["Python", "FastAPI", "Kubernetes", "Go"],
        "preferred_skills": ["Docker"],
        "keywords": ["Python", "FastAPI", "Kubernetes", "Go", "Docker"],
    })
    assert 0 <= result.match_score <= 100
    assert "Python" in result.matched_skills
    assert set(result.missing_skills) == {"Kubernetes", "Go"}
    assert "Career API" in result.relevant_projects
    assert any("Kubernetes" in r for r in result.recommendations)
