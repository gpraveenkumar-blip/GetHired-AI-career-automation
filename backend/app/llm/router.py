"""Task-aware model routing with explicit, transparent fallback."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NoProviderConfiguredError, ValidationError
from app.llm.fallback import Attempt, FallbackPolicy, execute_with_fallback
from app.llm.free_tiers import assert_model_allowed, policy_for
from app.llm.limits import quota_tracker
from app.llm.interfaces import LLMRequest, LLMResponse
from app.llm.manager import ProviderManager
from app.models.ai import AiModel, AiProvider, UserAiSettings

logger = logging.getLogger("gethired.llm.router")

TASKS = ("resume", "cover_letter", "portfolio", "job_analysis", "extraction")
DEFAULT_TASK = "resume"


@dataclass
class RouteTarget:
    provider: AiProvider
    model: Optional[str]
    label: str


@dataclass
class RouteResult:
    response: LLMResponse
    provider_key: str
    model: str
    provider_name: str
    fallback_used: bool
    attempts: List[Dict[str, Any]] = field(default_factory=list)
    routed_via: Optional[str] = None


class ModelRouter:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.manager = ProviderManager(session)

    async def plan(self, user_id: str, task: str, provider_id: Optional[str] = None,
                   model: Optional[str] = None) -> tuple[List[RouteTarget], UserAiSettings]:
        settings_row = await self.manager.get_settings(user_id)
        route = (settings_row.task_routes or {}).get(task) or {}
        targets: List[RouteTarget] = []

        if provider_id:
            override = await self._load_provider(provider_id, user_id)
            if override is None:
                raise ValidationError("The selected provider is unavailable or disabled")
            targets.append(RouteTarget(override, model or await self._pick_model(override), override.name))

        primary_id = None if provider_id else (route.get("provider_id") or settings_row.default_provider_id)
        route_model = route.get("model") or (
            settings_row.default_model_id if not route.get("provider_id") else None
        )

        if primary_id:
            primary = await self._load_provider(primary_id, user_id)
            if primary:
                targets.append(RouteTarget(primary, route_model or await self._pick_model(primary), primary.name))

        if not targets:
            fallback_provider = await self._first_enabled(user_id)
            if fallback_provider:
                targets.append(RouteTarget(
                    fallback_provider,
                    await self._pick_model(fallback_provider),
                    fallback_provider.name,
                ))

        if settings_row.fallback_enabled:
            for extra_id in route.get("fallbacks") or []:
                if any(t.provider.id == extra_id for t in targets):
                    continue
                extra = await self._load_provider(extra_id, user_id)
                if extra and extra.is_enabled:
                    targets.append(RouteTarget(extra, await self._pick_model(extra), extra.name))

        if not targets:
            raise NoProviderConfiguredError(
                "No AI provider is configured. Add a provider in AI Provider Settings first.",
                details={"task": task},
            )
        return targets, settings_row

    async def run(
        self,
        user_id: str,
        task: str,
        build_request: Callable[[str], LLMRequest],
        *,
        schema: Optional[Dict[str, Any]] = None,
        transport=None,
        provider_id: Optional[str] = None,
        model_override: Optional[str] = None,
    ) -> RouteResult:
        targets, settings_row = await self.plan(user_id, task, provider_id=provider_id, model=model_override)
        policy = FallbackPolicy(enabled=bool(settings_row.fallback_enabled), max_attempts=len(targets))
        attempts: List[Attempt] = []
        providers: Dict[str, Any] = {}

        for target in targets:
            instance = await self.manager.build_instance(target.provider, transport=transport)
            providers[target.label] = instance
            model_name = target.model or ""

            def make_runner(inst=instance, m=model_name, target=target):
                async def _run() -> LLMResponse:
                    assert_model_allowed(target.provider.provider_key, m or None)
                    policy = policy_for(target.provider.provider_key)
                    await quota_tracker.check(target.provider.provider_key, m, policy)
                    request = build_request(m)
                    if schema:
                        response = await inst.generate_structured(request, schema)
                    else:
                        response = await inst.generate(request)
                    await quota_tracker.record(
                        target.provider.provider_key, m, response.usage.total_tokens, policy)
                    return response
                return _run

            attempts.append(Attempt(label=target.label, run=make_runner()))

        response = await execute_with_fallback(attempts, policy)
        winner = next(
            (t for t in targets if t.label == policy.attempts_made[-1]["provider"]), targets[0]
        )
        return RouteResult(
            response=response,
            provider_key=winner.provider.provider_key,
            model=response.model or winner.model or "",
            provider_name=winner.provider.name,
            fallback_used=len(policy.attempts_made) > 1,
            attempts=policy.attempts_made,
            routed_via=(response.raw or {}).get("_routed_via"),
        )

    # -- helpers ---------------------------------------------------------
    async def _load_provider(self, provider_id: str, user_id: str) -> Optional[AiProvider]:
        record = await self.session.get(AiProvider, provider_id)
        if record is None or not record.is_enabled:
            return None
        if record.scope == "app" or record.user_id == user_id:
            return record
        return None

    async def _first_enabled(self, user_id: str) -> Optional[AiProvider]:
        result = await self.session.execute(
            select(AiProvider).where(
                AiProvider.is_enabled.is_(True),
                (AiProvider.user_id == user_id) | (AiProvider.scope == "app"),
            ).order_by(AiProvider.is_default.desc(), AiProvider.created_at)
        )
        return result.scalars().first()

    async def _pick_model(self, provider: AiProvider) -> Optional[str]:
        preferred = (provider.extra_config or {}).get("preferred_model")
        if preferred:
            return str(preferred)
        result = await self.session.execute(
            select(AiModel).where(AiModel.provider_id == provider.id, AiModel.is_available.is_(True))
        )
        row = result.scalars().first()
        if row:
            return row.model_id
        from app.llm.registry import get_spec

        spec = get_spec(provider.provider_key)
        return spec.default_models[0] if spec.default_models else None

    async def health(self, user_id: str) -> List[Dict[str, Any]]:
        result = await self.session.execute(
            select(AiProvider).where(
                (AiProvider.user_id == user_id) | (AiProvider.scope == "app")
            ).order_by(AiProvider.created_at)
        )
        out = []
        for record in result.scalars().unique():
            out.append({
                "id": record.id,
                "name": record.name,
                "provider_key": record.provider_key,
                "is_enabled": record.is_enabled,
                "is_default": record.is_default,
                "status": "disabled" if not record.is_enabled else (
                    "healthy" if record.last_test_ok else ("unhealthy" if record.last_test_ok is False else "untested")
                ),
                "last_tested_at": record.last_tested_at.isoformat() if record.last_tested_at else None,
                "last_message": record.last_test_message,
            })
        return out


async def set_task_route(session: AsyncSession, user_id: str, task: str, data) -> UserAiSettings:
    if task not in TASKS and task != "default":
        raise ValidationError(f"Unknown task '{task}'", details={"supported": list(TASKS)})
    manager = ProviderManager(session)
    settings_row = await manager.get_settings(user_id)
    routes = dict(settings_row.task_routes or {})
    routes[task] = {
        "provider_id": data.provider_id,
        "model": data.model,
        "fallbacks": list(data.fallbacks or []),
    }
    settings_row.task_routes = routes
    await session.commit()
    await session.refresh(settings_row)
    return settings_row
