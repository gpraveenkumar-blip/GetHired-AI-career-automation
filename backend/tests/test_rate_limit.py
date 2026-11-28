from app.core.config import settings
from app.core.rate_limit import reset_rate_limiter


async def test_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS", 2)
    monkeypatch.setattr(settings, "RATE_LIMIT_WINDOW_SECONDS", 60)
    reset_rate_limiter()

    assert (await client.get("/api/v1/health")).status_code == 200
    assert (await client.get("/api/v1/health")).status_code == 200
    blocked = await client.get("/api/v1/health")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    reset_rate_limiter()
