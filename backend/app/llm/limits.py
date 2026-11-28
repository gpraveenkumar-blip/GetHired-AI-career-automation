"""Per-provider quota tracking for free tiers.

Three modes:
  enforced  -> we count requests per minute/day and tokens per day ourselves
  delegated -> the upstream router (FreeLLMAPI) already tracks upstream caps
  none      -> local models, no quota

Counters live in process memory, which is correct for a single worker. With
several workers, `delegated` providers are unaffected and the enforced ones
under-count, so run one worker per container when FREE_ONLY is on.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

from app.core.errors import ProviderRateLimitError
from app.llm.free_tiers import QUOTA_ENFORCED, FreeTierPolicy, policy_for


class QuotaTracker:
    def __init__(self) -> None:
        self._minute: Dict[str, Tuple[int, int]] = {}
        self._day: Dict[str, Tuple[str, int, int]] = {}

    @staticmethod
    def _key(provider_key: str, model: Optional[str]) -> str:
        return f"{provider_key}:{model or '*'}"

    @staticmethod
    def _today() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def snapshot(self, provider_key: str, model: Optional[str] = None,
                 policy: Optional[FreeTierPolicy] = None) -> dict:
        policy = policy or policy_for(provider_key)
        if policy is None or policy.quota_mode != QUOTA_ENFORCED:
            return {"mode": getattr(policy, "quota_mode", "unknown"), "tracked": False}
        key = self._key(provider_key, model)
        now = time.time()
        bucket, count = self._minute.get(key, (int(now // 60), 0))
        if bucket != int(now // 60):
            count = 0
        day, day_requests, day_tokens = self._day.get(key, (self._today(), 0, 0))
        if day != self._today():
            day_requests, day_tokens = 0, 0
        limits = policy.limits or {}
        return {
            "mode": policy.quota_mode,
            "tracked": True,
            "requests_this_minute": count,
            "requests_today": day_requests,
            "tokens_today": day_tokens,
            "limits": dict(limits),
            "remaining_today": (limits.get("rpd") - day_requests) if limits.get("rpd") else None,
        }

    async def check(self, provider_key: str, model: Optional[str],
                    policy: Optional[FreeTierPolicy] = None) -> None:
        policy = policy or policy_for(provider_key)
        if policy is None or policy.quota_mode != QUOTA_ENFORCED:
            return
        limits = policy.limits or {}
        now = time.time()
        key = self._key(provider_key, model)

        rpm = limits.get("rpm")
        if rpm:
            bucket, count = self._minute.get(key, (int(now // 60), 0))
            if bucket == int(now // 60) and count >= rpm:
                retry_after = 60 - (now % 60)
                raise ProviderRateLimitError(
                    f"{policy.label}: local quota guard hit ({rpm} requests/minute).",
                    details={"quota": "rpm", "retry_after": round(retry_after, 1)},
                )

        rpd = limits.get("rpd")
        day, day_requests, day_tokens = self._day.get(key, (self._today(), 0, 0))
        if day != self._today():
            day_requests, day_tokens = 0, 0
        if rpd and day_requests >= rpd:
            raise ProviderRateLimitError(
                f"{policy.label}: daily free quota reached ({rpd} requests/day).",
                details={"quota": "rpd", "retry_after": 0},
            )
        tpd = limits.get("tpd")
        if tpd and day_tokens >= tpd:
            raise ProviderRateLimitError(
                f"{policy.label}: daily token budget reached ({tpd} tokens/day).",
                details={"quota": "tpd", "retry_after": 0},
            )

    async def record(self, provider_key: str, model: Optional[str], tokens: int = 0,
                     policy: Optional[FreeTierPolicy] = None) -> None:
        policy = policy or policy_for(provider_key)
        if policy is None or policy.quota_mode != QUOTA_ENFORCED:
            return
        now = time.time()
        key = self._key(provider_key, model)
        bucket, count = self._minute.get(key, (int(now // 60), 0))
        if bucket != int(now // 60):
            bucket, count = int(now // 60), 0
        self._minute[key] = (bucket, count + 1)

        day, day_requests, day_tokens = self._day.get(key, (self._today(), 0, 0))
        if day != self._today():
            day, day_requests, day_tokens = self._today(), 0, 0
        self._day[key] = (day, day_requests + 1, day_tokens + max(0, tokens))

    def reset(self) -> None:
        self._minute.clear()
        self._day.clear()


quota_tracker = QuotaTracker()


def reset_quota_tracker() -> None:
    quota_tracker.reset()
