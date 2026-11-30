"""Gap-fix plan: propose, approve, then rebuild the resume."""
JD = ("Generative AI Engineer at Digitals AI. Requirements: Python, FastAPI, Kubernetes, Go. "
      "0-3 years of experience building LLM applications.")


async def test_plan_proposes_without_writing(client, auth, profile):
    response = await client.post("/api/v1/jobs/gap-plan", headers=auth,
                                 json={"description": JD})
    assert response.status_code == 200, response.text
    body = response.json()

    by_name = {s["skill"].lower(): s for s in body["skills"]}
    assert "python" in by_name and by_name["python"]["already_in_profile"] is True
    assert "kubernetes" in by_name
    assert by_name["kubernetes"]["safe_to_claim"] is False
    assert body["disclaimer"]

    # The plan must not modify the profile.
    profile_after = (await client.get("/api/v1/profile", headers=auth)).json()
    assert profile_after["version"] == 1


async def test_apply_adds_only_approved_skills(client, auth, profile, mock_provider, monkeypatch):
    from tests import conftest

    monkeypatch.setitem(conftest.JOB_ANALYSIS_PAYLOAD, "required_skills",
                        ["Python", "FastAPI", "Kubernetes"])

    response = await client.post("/api/v1/jobs/gap-plan/apply", headers=auth, json={
        "description": JD, "job_title": "Generative AI Engineer", "company": "Digitals AI",
        "approved_skills": ["Kubernetes", "Blockchain"],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["added_skills"] == ["Kubernetes"]
    assert body["skipped_skills"] == ["Blockchain"]      # not part of this job's requirements
    assert body["profile_version"] == 2
    assert body["resume"]["id"]

    updated = (await client.get("/api/v1/profile", headers=auth)).json()
    assert "Kubernetes" in updated["technical_skills"]
    assert "Blockchain" not in updated["technical_skills"]


async def test_apply_without_approvals_changes_nothing(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/jobs/gap-plan/apply", headers=auth, json={
        "description": JD, "approved_skills": []})
    assert response.status_code == 200
    body = response.json()
    assert body["added_skills"] == []
    assert body["profile_version"] == 1          # no new profile version
    assert body["resume"]["id"]                  # resume still rebuilt


async def test_apply_requires_a_job_description(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/jobs/gap-plan/apply", headers=auth,
                                 json={"approved_skills": ["Kubernetes"]})
    assert response.status_code == 422


async def test_apply_rejects_unknown_job_id(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/jobs/gap-plan", headers=auth,
                                 json={"job_description_id": "does-not-exist"})
    assert response.status_code == 404
