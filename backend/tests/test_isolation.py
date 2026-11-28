JD = "Backend Engineer at Northwind. Python, FastAPI, PostgreSQL. Ship backend services."


async def test_providers_are_user_scoped(client, auth, second_auth, mock_provider):
    other = await client.get("/api/v1/providers", headers=second_auth)
    assert other.json() == []

    forbidden = await client.get(f"/api/v1/providers/{mock_provider['id']}", headers=second_auth)
    assert forbidden.status_code == 404

    delete = await client.delete(f"/api/v1/providers/{mock_provider['id']}", headers=second_auth)
    assert delete.status_code == 404


async def test_resumes_and_documents_are_user_scoped(client, auth, second_auth, profile, mock_provider,
                                                     resume_text):
    resume = (await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})).json()
    doc = (await client.post("/api/v1/upload/resume", headers=auth,
                             files={"file": ("r.txt", resume_text.encode(), "text/plain")})).json()["document"]

    assert (await client.get(f"/api/v1/resumes/{resume['id']}", headers=second_auth)).status_code == 404
    assert (await client.get(f"/api/v1/resumes/{resume['id']}/download?format=pdf",
                             headers=second_auth)).status_code == 404
    assert (await client.get(f"/api/v1/documents/{doc['id']}", headers=second_auth)).status_code == 404
    assert (await client.get("/api/v1/documents", headers=second_auth)).json()["total"] == 0
    assert (await client.get("/api/v1/resumes", headers=second_auth)).json()["total"] == 0
    assert (await client.get("/api/v1/history", headers=second_auth)).json()["total"] == 0


async def test_profiles_are_separate(client, auth, second_auth, profile):
    mine = (await client.get("/api/v1/profile", headers=auth)).json()
    assert mine["user_id"] != ""
    assert (await client.get("/api/v1/profile", headers=second_auth)).status_code == 404
