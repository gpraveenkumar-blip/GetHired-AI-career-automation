import pytest
from sqlalchemy import select

from app.core.encryption import get_cipher
from app.models.ai import AiProvider


async def test_catalog_lists_all_supported_providers(client):
    response = await client.get("/api/v1/providers/catalog")
    assert response.status_code == 200
    keys = {item["key"] for item in response.json()}
    for expected in ("sarvam", "openai", "gemini", "anthropic", "groq", "openrouter", "deepseek",
                     "mistral", "together", "fireworks", "cerebras", "ollama", "lm_studio", "vllm",
                     "llama_cpp", "localai", "openai_compatible", "custom"):
        assert expected in keys


async def test_create_provider_encrypts_key(client, auth, session):
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "openai", "name": "My OpenAI", "api_key": "sk-test-abcdef123456",
        "is_default": True})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["api_key_hint"] and "sk-test-abcdef123456" not in str(body)
    assert "api_key" not in body

    row = (await session.execute(select(AiProvider).where(AiProvider.id == body["id"]))).scalar_one()
    assert row.api_key_encrypted != "sk-test-abcdef123456"
    assert get_cipher().decrypt(row.api_key_encrypted) == "sk-test-abcdef123456"


async def test_api_key_required_for_cloud_provider(client, auth):
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "openai", "name": "No key"})
    assert response.status_code == 422
    assert "API key" in response.json()["error"]["message"]


async def test_unknown_provider_rejected(client, auth):
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "not-a-provider", "name": "X", "api_key": "k"})
    assert response.status_code == 422


async def test_duplicate_name_conflict(client, auth):
    payload = {"provider_key": "mock", "name": "Same Name"}
    assert (await client.post("/api/v1/providers", headers=auth, json=payload)).status_code == 201
    assert (await client.post("/api/v1/providers", headers=auth, json=payload)).status_code == 409


async def test_replace_and_clear_api_key(client, auth, session):
    created = (await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "openai", "name": "Rotate me", "api_key": "sk-old-key-111111"})).json()

    replaced = await client.put(f"/api/v1/providers/{created['id']}/api-key", headers=auth,
                                json={"api_key": "sk-new-key-222222"})
    assert replaced.status_code == 200
    row = await session.get(AiProvider, created["id"])
    await session.refresh(row)
    assert get_cipher().decrypt(row.api_key_encrypted) == "sk-new-key-222222"

    cleared = await client.put(f"/api/v1/providers/{created['id']}/api-key", headers=auth,
                               json={"api_key": None})
    assert cleared.status_code == 200
    await session.refresh(row)
    assert row.api_key_encrypted is None
    assert row.api_key_hint is None


async def test_rotate_credential_endpoint(client, auth, session):
    created = (await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "groq", "name": "Groq key", "api_key": "gsk-key-123456"})).json()
    response = await client.post(f"/api/v1/providers/{created['id']}/rotate-key", headers=auth)
    assert response.status_code == 200
    row = await session.get(AiProvider, created["id"])
    await session.refresh(row)
    assert get_cipher().decrypt(row.api_key_encrypted) == "gsk-key-123456"


async def test_test_connection_and_models(client, auth, mock_provider):
    test = await client.post(f"/api/v1/providers/{mock_provider['id']}/test", headers=auth)
    assert test.status_code == 200
    assert test.json()["ok"] is True

    models = await client.get(f"/api/v1/providers/{mock_provider['id']}/models?refresh=true", headers=auth)
    assert models.status_code == 200
    assert {m["model_id"] for m in models.json()} == {"mock-1", "mock-2"}

    all_models = await client.get("/api/v1/models", headers=auth)
    assert all_models.status_code == 200
    assert len(all_models.json()) == 2


async def test_update_provider_settings(client, auth, mock_provider):
    response = await client.put(f"/api/v1/providers/{mock_provider['id']}", headers=auth,
                                json={"name": "Renamed Mock", "is_enabled": False})
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed Mock"
    assert response.json()["is_enabled"] is False


async def test_delete_provider(client, auth, mock_provider):
    response = await client.delete(f"/api/v1/providers/{mock_provider['id']}", headers=auth)
    assert response.status_code == 204
    assert (await client.get(f"/api/v1/providers/{mock_provider['id']}", headers=auth)).status_code == 404
    listing = await client.get("/api/v1/providers", headers=auth)
    assert listing.json() == []


async def test_local_provider_needs_no_key(client, auth):
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "ollama", "name": "Local Ollama",
        "base_url": "http://localhost:11434"})
    assert response.status_code == 201
    assert response.json()["api_key_hint"] is None


async def test_metadata_ip_blocked(client, auth):
    response = await client.post("/api/v1/providers", headers=auth, json={
        "provider_key": "custom", "name": "SSRF", "base_url": "http://169.254.169.254/latest"})
    assert response.status_code == 422
