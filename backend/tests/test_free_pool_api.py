"""The free-model pool API: inspection, provisioning and routing."""
from app.core.config import settings


async def test_describe_chain_lists_all_six_providers(client, auth):
    response = await client.get("/api/v1/free-models", headers=auth)
    assert response.status_code == 200
    body = response.json()
    keys = [slot["provider_key"] for slot in body["chain"]]
    assert keys == ["freellmapi", "openrouter", "opencode", "kilo", "groq", "ollama"]
    assert body["free_only"] is True
    # No keys in the test environment: the key-requiring slots are not configured.
    by_key = {slot["provider_key"]: slot for slot in body["chain"]}
    assert by_key["freellmapi"]["configured"] is False
    assert by_key["ollama"]["configured"] is True
    assert len(body["policies"]) == 6


async def test_apply_chain_provisions_and_routes(client, auth, session):
    response = await client.post("/api/v1/free-models/apply", headers=auth)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["applied"] is True
    # freellmapi/openrouter/groq need keys; opencode is the first usable slot.
    assert report["primary"]["provider_key"] == "opencode"
    assert {skip["provider_key"] for skip in report["skipped"]} >= {"freellmapi", "openrouter", "groq"}

    settings_row = await client.get("/api/v1/settings/ai", headers=auth)
    routes = settings_row.json()["task_routes"]
    assert set(routes) == {"resume", "cover_letter", "portfolio", "job_analysis", "extraction"}
    assert routes["resume"]["model"] == "big-pickle"
    assert settings_row.json()["fallback_enabled"] is True

    providers = (await client.get("/api/v1/providers", headers=auth)).json()
    by_key = {p["provider_key"]: p for p in providers}
    assert by_key["opencode"]["extra_config"]["preferred_model"] == "big-pickle"


async def test_apply_uses_freellmapi_first_when_key_present(client, auth, monkeypatch):
    monkeypatch.setattr(settings, "FREELLMAPI_API_KEY", "freellmapi-test-key")
    report = (await client.post("/api/v1/free-models/apply", headers=auth)).json()
    assert report["primary"]["provider_key"] == "freellmapi"
    assert report["primary"]["model"] == "auto"

    providers = (await client.get("/api/v1/providers", headers=auth)).json()
    freellmapi = next(p for p in providers if p["provider_key"] == "freellmapi")
    assert freellmapi["api_key_hint"]
    assert freellmapi["base_url"].startswith("http://localhost:3001")


async def test_apply_twice_is_idempotent(client, auth):
    first = (await client.post("/api/v1/free-models/apply", headers=auth)).json()
    second = (await client.post("/api/v1/free-models/apply", headers=auth)).json()
    assert first["primary"]["provider_id"] == second["primary"]["provider_id"]
    providers = (await client.get("/api/v1/providers", headers=auth)).json()
    assert len([p for p in providers if p["provider_key"] == "opencode"]) == 1


async def test_paid_model_rejected_on_route(client, auth):
    provider = (await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "groq", "name": "Groq", "api_key": "gsk-test"})).json()
    response = await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": provider["id"], "model": "llama-3.3-70b-versatile"})
    assert response.status_code == 422
    assert "not a free Groq model" in response.json()["error"]["message"]

    allowed = await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": provider["id"], "model": "openai/gpt-oss-120b"})
    assert allowed.status_code == 200
