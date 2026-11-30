"""Requirement table: posting vs profile vs resume, with honest statuses."""
JD = ("Generative AI Engineer at Digitals AI. Requirements: Python, FastAPI, Kubernetes, Go. "
      "Preferred: Docker. 2+ years of experience building LLM applications.")


async def test_table_separates_profile_from_resume(client, auth, profile):
    response = await client.post("/api/v1/jobs/requirements", headers=auth,
                                 json={"description": JD})
    assert response.status_code == 200, response.text
    body = response.json()
    rows = {r["requirement"].lower(): r for r in body["rows"]}

    # In the profile but no resume yet -> a quick win, not a gap.
    assert rows["python"]["status"] == "in_profile_not_resume"
    assert rows["python"]["profile_evidence"]
    # Nothing anywhere -> a real gap.
    assert rows["kubernetes"]["status"] == "missing"
    assert rows["kubernetes"]["profile_evidence"] is None
    assert "kubernetes" in [g.lower() for g in body["top_gaps"]]
    assert "python" in [g.lower() for g in body["quick_wins"]]


async def test_missing_rows_come_first(client, auth, profile):
    body = (await client.post("/api/v1/jobs/requirements", headers=auth,
                              json={"description": JD})).json()
    statuses = [r["status"] for r in body["rows"]]
    assert statuses[0] == "missing"
    assert statuses == sorted(statuses, key=lambda s: {"missing": 0, "in_profile_not_resume": 1,
                                                       "in_resume_not_profile": 2, "matched": 3}[s])


async def test_resume_evidence_marks_a_match(client, auth, profile, mock_provider):
    resume = (await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Generative AI Engineer", "job_description": JD})).json()

    body = (await client.post("/api/v1/jobs/requirements", headers=auth, json={
        "description": JD, "resume_id": resume["id"]})).json()
    rows = {r["requirement"].lower(): r for r in body["rows"]}
    assert body["resume_id"] == resume["id"]
    assert rows["python"]["status"] in ("matched", "in_profile_not_resume")
    assert rows["python"]["resume_evidence"] is not None


async def test_defaults_to_the_latest_resume(client, auth, profile, mock_provider):
    await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Generative AI Engineer", "job_description": JD})
    body = (await client.post("/api/v1/jobs/requirements", headers=auth,
                              json={"description": JD})).json()
    assert body["resume_id"]


async def test_requires_a_job_description(client, auth, profile):
    response = await client.post("/api/v1/jobs/requirements", headers=auth, json={})
    assert response.status_code == 422


async def test_unknown_resume_is_404(client, auth, profile):
    response = await client.post("/api/v1/jobs/requirements", headers=auth, json={
        "description": JD, "resume_id": "not-a-real-resume"})
    assert response.status_code == 404
