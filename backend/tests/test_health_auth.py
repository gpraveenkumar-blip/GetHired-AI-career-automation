import pytest


async def test_root_and_health(client):
    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["app"] == "GetHired"

    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "x-request-id" in {k.lower() for k in health.headers}


async def test_register_login_and_me(client):
    register = await client.post("/api/v1/auth/register", json={
        "email": "new@example.com", "password": "strongpassword123", "full_name": "New User"})
    assert register.status_code == 201
    token = register.json()["access_token"]
    assert register.json()["user"]["email"] == "new@example.com"

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "New User"

    login = await client.post("/api/v1/auth/login", json={
        "email": "new@example.com", "password": "strongpassword123"})
    assert login.status_code == 200
    assert login.json()["access_token"]


async def test_duplicate_email_rejected(client):
    payload = {"email": "dup@example.com", "password": "strongpassword123"}
    assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 201
    second = await client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"


async def test_wrong_password(client):
    await client.post("/api/v1/auth/register", json={
        "email": "pw@example.com", "password": "strongpassword123"})
    response = await client.post("/api/v1/auth/login", json={
        "email": "pw@example.com", "password": "wrongpassword"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_failed"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nonsense"}])
async def test_protected_route_requires_valid_token(client, headers):
    response = await client.get("/api/v1/profile", headers=headers)
    assert response.status_code == 401


async def test_validation_error_shape(client):
    response = await client.post("/api/v1/auth/register", json={"email": "not-an-email", "password": "short"})
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert body["details"]["fields"]
