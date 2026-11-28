"""Transparent, opt-in fallback execution.

Rules enforced here:
  * No fallback at all when the policy is disabled.
  * Authentication/validation failures are never retried on another provider.
  * Only transient failures (timeout, rate limit, upstream 5xx) move down the chain.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, List, Optional

from app.core.errors import (
    AppError,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ValidationError,
)

logger = logging.getLogger("gethired.llm.fallback")


@dataclass
class Attempt:
    label: str
    run: Callable[[], Awaitable[Any]]


@dataclass
class FallbackPolicy:
    enabled: bool = True
    max_attempts: int = 3
    retry_transient: bool = True
    attempts_made: List[dict] = field(default_factory=list)

    def is_fallback_eligible(self, exc: BaseException) -> bool:
        if isinstance(exc, (ProviderAuthError, ValidationError)):
            return False
        if isinstance(exc, (ProviderTimeoutError, ProviderRateLimitError)):
            return self.retry_transient
        if isinstance(exc, ProviderError):
            return self.retry_transient and (exc.status_code >= 500 or exc.status_code == 502)
        return False


async def execute_with_fallback(attempts: List[Attempt], policy: Optional[FallbackPolicy] = None) -> Any:
    policy = policy or FallbackPolicy()
    if not attempts:
        raise ProviderError("No AI provider is configured for this task")
    ordered = attempts if policy.enabled else attempts[:1]
    last_exc: BaseException | None = None
    for index, attempt in enumerate(ordered[: policy.max_attempts]):
        try:
            result = await attempt.run()
            policy.attempts_made.append({"provider": attempt.label, "status": "success", "position": index})
            return result
        except AppError as exc:
            policy.attempts_made.append(
                {"provider": attempt.label, "status": "error", "position": index, "code": exc.code}
            )
            last_exc = exc
            if not policy.is_fallback_eligible(exc) or index == len(ordered) - 1:
                raise
            logger.info("falling back from %s after %s", attempt.label, exc.code)
        except Exception as exc:  # unexpected: never mask, never loop
            policy.attempts_made.append({"provider": attempt.label, "status": "error", "position": index})
            raise exc
    if last_exc:
        raise last_exc
    raise ProviderError("All AI providers failed")
