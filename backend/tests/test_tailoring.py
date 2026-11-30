"""Approval-gated resume tailoring: propose, approve selectively, save."""
JD = ("Generative AI Engineer at Digitals AI. Requirements: Python, FastAPI, Kubernetes. "
      "Build LLM applications with RAG and evaluation harnesses.")


async def _plan(client, auth, mock_provider):
    return await client.post("/api/v1/resumes/tailor/plan", headers=auth, json={
        "job_title": "Generative AI Engineer", "company": "Digitals AI",
        "job_description": JD})


async def test_plan_returns_sections_without_saving_a_resume(client, auth, profile, mock_provider):
    response = await _plan(client, auth, mock_provider)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending"
    ids = [s["id"] for s in body["sections"]]
    assert "summary" in ids and "skills" in ids
    assert any(i.startswith("experience-") or i.startswith("project-") for i in ids)

    # Nothing saved yet.
    listing = await client.get("/api/v1/resumes", headers=auth)
    assert listing.json()["total"] == 0


async def test_approving_selected_sections_saves_a_resume(client, auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()

    response = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                                 headers=auth, json={
                                     "decisions": [{"id": "summary", "approved": True},
                                                   {"id": "skills", "approved": True}]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "approved"
    assert "summary" in body["approved_sections"]
    assert body["resume"]["id"]

    listing = await client.get("/api/v1/resumes", headers=auth)
    assert listing.json()["total"] == 1


async def test_rejected_sections_keep_the_original_wording(client, auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()

    response = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                                 headers=auth, json={
                                     "decisions": [{"id": "summary", "approved": False},
                                                   {"id": "skills", "approved": False}]})
    assert response.status_code == 200
    resume = (await client.get(f"/api/v1/resumes/{response.json()['resume']['id']}",
                               headers=auth)).json()

    # Original profile values survive when the proposal is rejected.
    assert resume["content"]["summary"] == profile["summary"]
    assert sorted(resume["content"]["skills"]) == sorted(profile["technical_skills"])


async def test_edited_text_is_applied(client, auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()

    response = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                                 headers=auth, json={
                                     "decisions": [{"id": "summary", "approved": True,
                                                    "edited_text": "My own edited summary."}]})
    assert response.status_code == 200
    resume = (await client.get(f"/api/v1/resumes/{response.json()['resume']['id']}",
                               headers=auth)).json()
    assert resume["content"]["summary"] == "My own edited summary."


async def test_cannot_approve_twice(client, auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()
    first = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                              headers=auth, json={"decisions": [{"id": "summary", "approved": True}]})
    assert first.status_code == 200
    second = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                               headers=auth, json={"decisions": []})
    assert second.status_code == 409


async def test_reject_then_approve_is_blocked(client, auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()
    rejected = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/reject", headers=auth)
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    blocked = await client.post(f"/api/v1/resumes/tailor/{proposal['id']}/approve",
                                headers=auth, json={"decisions": []})
    assert blocked.status_code == 409


async def test_proposal_is_private_to_the_owner(client, auth, second_auth, profile, mock_provider):
    proposal = (await _plan(client, auth, mock_provider)).json()
    assert (await client.get(f"/api/v1/resumes/tailor/{proposal['id']}",
                             headers=second_auth)).status_code == 404
