"""Task routing, provider switching and transparent fallback behaviour."""
import pytest

from app.core.errors import ProviderAuthError, ProviderTimeoutError
from app.llm.interfaces import LLMRequest, LLMResponse, ModelInfo, ProviderCapabilities
from app.llm.registry import ProviderSpec, register_provider
from app.llm.base import BaseProvider

JD = ("Backend Engineer at Northwind. Requirements: Python, FastAPI, PostgreSQL. "
      "Design and ship backend services. 2+ years of experience.")


class FlakyProvider(BaseProvider):
    provider_key = "flaky"
    label = "Flaky Provider"
    default_base_url = "http://localhost:9999"
    default_models = ["flaky-1"]
    requires_api_key = False
    is_local = True
    category = "local"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        raise ProviderTimeoutError("Flaky provider timed out")

    async def list_models(self):
        return [ModelInfo(id="flaky-1")]

    async def get_capabilities(self, model=None):
        return ProviderCapabilities(structured_output=True)


class DeniedProvider(FlakyProvider):
    provider_key = "denied"
    label = "Denied Provider"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        raise ProviderAuthError("Denied provider rejected the key")


register_provider(ProviderSpec(key="flaky", label="Flaky Provider", adapter=FlakyProvider,
                               category="local", default_base_url="http://localhost:9999",
                               requires_api_key=False, is_local=True, default_models=["flaky-1"]))
register_provider(ProviderSpec(key="denied", label="Denied Provider", adapter=DeniedProvider,
                               category="local", default_base_url="http://localhost:9999",
                               requires_api_key=False, is_local=True, default_models=["flaky-1"]))


async def _create(client, auth, key, name, default=False):
    response = await client.post("/api/v1/providers", headers=auth,
                                 json={"provider_key": key, "name": name, "is_default": default})
    assert response.status_code == 201, response.text
    return response.json()


async def test_task_route_settings_persist(client, auth, mock_provider):
    route = await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": mock_provider["id"], "model": "mock-2", "fallbacks": []})
    assert route.status_code == 200
    assert route.json()["task_routes"]["resume"]["model"] == "mock-2"

    settings = await client.get("/api/v1/settings/ai", headers=auth)
    assert settings.json()["task_routes"]["resume"]["provider_id"] == mock_provider["id"]

    update = await client.put("/api/v1/settings/ai", headers=auth,
                              json={"fallback_enabled": False, "default_provider_id": mock_provider["id"]})
    assert update.json()["fallback_enabled"] is False


async def test_unknown_task_rejected(client, auth, mock_provider):
    response = await client.put("/api/v1/settings/ai/tasks/nonsense", headers=auth,
                                json={"provider_id": mock_provider["id"]})
    assert response.status_code == 422


async def test_fallback_chain_used_when_enabled(client, auth, profile, mock_provider):
    flaky = await _create(client, auth, "flaky", "Flaky")
    await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": flaky["id"], "model": "flaky-1", "fallbacks": [mock_provider["id"]]})
    await client.put("/api/v1/settings/ai", headers=auth, json={"fallback_enabled": True})

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 201, response.text
    assert response.json()["provider_key"] == "mock"
    assert response.json()["content"]["validation"]["fallback_used"] is True


async def test_no_fallback_when_disabled(client, auth, profile, mock_provider):
    flaky = await _create(client, auth, "flaky", "Flaky")
    await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": flaky["id"], "model": "flaky-1", "fallbacks": [mock_provider["id"]]})
    await client.put("/api/v1/settings/ai", headers=auth, json={"fallback_enabled": False})

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "provider_timeout"


async def test_auth_failure_never_falls_back(client, auth, profile, mock_provider):
    denied = await _create(client, auth, "denied", "Denied")
    await client.put("/api/v1/settings/ai/tasks/resume", headers=auth, json={
        "provider_id": denied["id"], "model": "flaky-1", "fallbacks": [mock_provider["id"]]})
    await client.put("/api/v1/settings/ai", headers=auth, json={"fallback_enabled": True})

    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD})
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "provider_auth_error"
    assert "Denied provider rejected the key" in response.json()["error"]["message"]


async def test_explicit_provider_override(client, auth, profile, mock_provider):
    other = await _create(client, auth, "mock", "Second Mock")
    response = await client.post("/api/v1/resumes/generate", headers=auth, json={
        "job_title": "Backend Engineer", "job_description": JD,
        "provider_id": other["id"], "model": "mock-2"})
    assert response.status_code == 201
    assert response.json()["model_id"] == "mock-2"


async def test_provider_health_endpoint(client, auth, mock_provider):
    await client.post(f"/api/v1/providers/{mock_provider['id']}/test", headers=auth)
    health = await client.get("/api/v1/health/providers", headers=auth)
    assert health.status_code == 200
    body = health.json()
    assert body["total"] == 1
    assert body["providers"][0]["status"] == "healthy"


async def test_switching_default_provider(client, auth, mock_provider):
    second = await _create(client, auth, "mock", "Second Mock")
    response = await client.put("/api/v1/settings/ai", headers=auth,
                                json={"default_provider_id": second["id"]})
    assert response.status_code == 200
    assert response.json()["default_provider_id"] == second["id"]
