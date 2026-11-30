"""ATS scoring, original-vs-tailored comparison, and the email templates."""
JD = ("Generative AI Engineer at Digitals AI. Requirements: Python, FastAPI, Kubernetes, RAG. "
      "Preferred: Docker, LangGraph. 0-3 years building LLM applications.")


async def _generate_resume(client, auth, mock_provider):
    return (await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Generative AI Engineer", "company": "Digitals AI",
        "job_description": JD})).json()


async def test_score_a_generated_resume(client, auth, profile, mock_provider):
    resume = await _generate_resume(client, auth, mock_provider)
    response = await client.post("/api/v1/ats/score", headers=auth, json={
        "description": JD, "resume_id": resume["id"]})
    assert response.status_code == 200, response.text
    body = response.json()

    assert 0 <= body["overall_score"] <= 100
    assert sum(item["weight"] for item in body["subscores"].values()) == 100
    assert set(body["subscores"]) == {
        "keyword_alignment", "skills_alignment", "experience_relevance", "education",
        "projects_achievements", "formatting", "contact_completeness", "language_readability"}
    assert "not an employer's ATS result" in body["disclaimer"]
    assert body["methodology"]["weights"]["keyword_alignment"] == 25


async def test_score_an_uploaded_document(client, auth, resume_text):
    upload = await client.post("/api/v1/upload/resume", headers=auth,
                               files={"file": ("r.txt", resume_text.encode(), "text/plain")})
    doc_id = upload.json()["document"]["id"]
    response = await client.post("/api/v1/ats/score", headers=auth, json={
        "description": JD, "document_id": doc_id})
    assert response.status_code == 200
    assert response.json()["overall_score"] > 0


async def test_score_requires_a_resume(client, auth, profile):
    response = await client.post("/api/v1/ats/score", headers=auth, json={"description": JD})
    assert response.status_code == 422


async def test_score_requires_a_job_description(client, auth, profile, mock_provider):
    resume = await _generate_resume(client, auth, mock_provider)
    response = await client.post("/api/v1/ats/score", headers=auth, json={"resume_id": resume["id"]})
    assert response.status_code == 422


async def test_compare_original_with_tailored(client, auth, profile, mock_provider, resume_text):
    tailored = await _generate_resume(client, auth, mock_provider)
    upload = await client.post("/api/v1/upload/resume", headers=auth,
                               files={"file": ("r.txt", resume_text.encode(), "text/plain")})
    doc_id = upload.json()["document"]["id"]

    response = await client.post("/api/v1/ats/compare", headers=auth, json={
        "description": JD, "original_document_id": doc_id, "tailored_resume_id": tailored["id"]})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["original"]["overall_score"] >= 0
    assert body["tailored"]["overall_score"] >= 0
    assert body["delta"] == body["tailored"]["overall_score"] - body["original"]["overall_score"]
    assert isinstance(body["newly_matched_keywords"], list)


async def test_email_templates_are_the_supplied_three(client):
    response = await client.get("/api/v1/emails/templates")
    assert response.status_code == 200
    assert [t["key"] for t in response.json()] == ["experienced", "fresher", "follow_up"]


async def test_generate_email_with_provider(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/emails/generate", headers=auth, json={
        "template": "fresher", "company": "Digitals AI", "job_title": "Generative AI Engineer",
        "job_description": JD})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["subject"] and body["body"]
    assert body["template"] == "fresher"
    assert not body["unfilled_placeholders"]


async def test_generate_email_without_provider_uses_the_template(client, auth, profile):
    response = await client.post("/api/v1/emails/generate", headers=auth, json={
        "template": "fresher", "company": "Digitals AI", "job_title": "Generative AI Engineer"})
    assert response.status_code == 200
    body = response.json()
    assert "Digitals AI" in body["body"]
    assert body["provider_key"] is None          # deterministic fill, no AI needed
    assert "[" not in body["body"]


async def test_follow_up_template_uses_hiring_manager(client, auth, profile, mock_provider):
    response = await client.post("/api/v1/emails/generate", headers=auth, json={
        "template": "follow_up", "company": "Digitals AI", "job_title": "GenAI Engineer",
        "hiring_manager": "Priya Sharma"})
    assert response.status_code == 200
    assert "Follow-Up" in response.json()["subject"]
