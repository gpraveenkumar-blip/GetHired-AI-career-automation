from tests.conftest import SAMPLE_PROFILE


async def test_create_read_update_profile(client, auth):
    created = await client.post("/api/v1/profile", headers=auth, json=SAMPLE_PROFILE)
    assert created.status_code == 201
    body = created.json()
    assert body["version"] == 1
    assert body["is_current"] is True
    assert len(body["experiences"]) == 1
    assert body["education"][0]["institution"] == "State University"

    fetched = await client.get("/api/v1/profile", headers=auth)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]

    updated_payload = dict(SAMPLE_PROFILE)
    updated_payload["headline"] = "Senior Backend Engineer"
    updated = await client.put("/api/v1/profile", headers=auth, json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["headline"] == "Senior Backend Engineer"
    assert updated.json()["id"] != body["id"]


async def test_profile_versioning_and_restore(client, auth):
    first = (await client.post("/api/v1/profile", headers=auth, json=SAMPLE_PROFILE)).json()
    changed = dict(SAMPLE_PROFILE, headline="Changed Headline")
    await client.put("/api/v1/profile", headers=auth, json=changed)

    versions = await client.get("/api/v1/profile/versions", headers=auth)
    assert versions.status_code == 200
    assert len(versions.json()) == 2

    restored = await client.post(f"/api/v1/profile/versions/{first['id']}/restore", headers=auth)
    assert restored.status_code == 200
    assert restored.json()["headline"] == "Backend Engineer"
    assert restored.json()["version"] == 3


async def test_profile_missing_returns_404(client, auth):
    response = await client.get("/api/v1/profile", headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


async def test_profile_export_and_delete(client, auth, profile):
    export = await client.get("/api/v1/profile/export", headers=auth)
    assert export.status_code == 200
    assert export.json()["profile"]["full_name"] == "Test User"

    deleted = await client.delete("/api/v1/profile", headers=auth)
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/profile", headers=auth)).status_code == 404


async def test_profile_import_from_extraction(client, auth):
    payload = {
        "full_name": "Imported User", "email": "imported@example.com",
        "technical_skills": ["Python", "FastAPI"], "headline": "Backend Engineer",
        "experiences": [{"kind": "work", "company": "Acme Corp", "title": "Engineer",
                         "highlights": ["Built services"]}],
        "education": [{"institution": "State University", "degree": "B.Tech"}],
        "projects": [{"name": "Portfolio API"}], "confidence": 0.8,
    }
    response = await client.post("/api/v1/profile/import", headers=auth, json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["full_name"] == "Imported User"
    assert body["experience_level"] == "experienced"
