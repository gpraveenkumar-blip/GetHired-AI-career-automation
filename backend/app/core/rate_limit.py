"""Dependency-based fixed-window rate limiter.

Uses Redis when available, otherwise an in-process counter (correct for a single
worker; production deployments use Redis via REDIS_URL).
"""
from __future__ import annotations

import time
from typing import Dict, Tuple

from fastapi import Request

from app.core.config import settings
from app.core.errors import RateLimitError

_memory: Dict[str, Tuple[int, float]] = {}
_redis_client = None
_redis_checked = False


def _redis():
    global _redis_client, _redis_checked
    if _redis_checked:
        return _redis_client
    _redis_checked = True
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)
        _redis_client = client
    except Exception:  # pragma: no cover - redis optional
        _redis_client = None
    return _redis_client


def reset_rate_limiter() -> None:
    global _redis_client, _redis_checked
    _memory.clear()
    _redis_client = None
    _redis_checked = False


async def rate_limiter(request: Request) -> None:
    identity = "anonymous"
    user = getattr(request.state, "user_id", None)
    if user:
        identity = f"user:{user}"
    elif request.client:
        identity = f"ip:{request.client.host}"
    key = f"rl:{identity}:{request.url.path}"
    window = settings.RATE_LIMIT_WINDOW_SECONDS
    limit = settings.RATE_LIMIT_REQUESTS
    now = time.time()

    client = _redis()
    if client is not None:
        try:
            bucket = int(now // window)
            rkey = f"{key}:{bucket}"
            count = await client.incr(rkey)
            if count == 1:
                await client.expire(rkey, window + 1)
            if count > limit:
                raise RateLimitError("Too many requests, please slow down")
            return
        except RateLimitError:
            raise
        except Exception:  # redis down -> fall back to memory
            pass

    count, started = _memory.get(key, (0, now))
    if now - started >= window:
        count, started = 0, now
    count += 1
    _memory[key] = (count, started)
    if count > limit:
        raise RateLimitError("Too many requests, please slow down")
