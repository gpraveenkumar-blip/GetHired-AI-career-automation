"""The configurable free-model pool.

`FREE_MODEL_CHAIN` is the single switch: an ordered list of provider:model
slots. This module parses it, provisions the provider records it needs, and
writes the task routes in one operation, so switching free providers never
touches core generation logic.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import get_cipher
from app.core.errors import ValidationError
from app.llm.free_tiers import AUTH_REQUIRED, policy_for
from app.llm.limits import quota_tracker
from app.llm.registry import get_spec
from app.llm.router import TASKS
from app.models.ai import AiProvider, UserAiSettings

ENV_KEYS = {
    "freellmapi": "FREELLMAPI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "opencode": "OPENCODE_API_KEY",
    "kilo": "KILO_API_KEY",
    "groq": "GROQ_API_KEY",
    "ollama": None,
}


@dataclass(frozen=True)
class FreeSlot:
    provider_key: str
    model: str
    priority: int


def _env_key(provider_key: str) -> Optional[str]:
    name = ENV_KEYS.get(provider_key)
    value = getattr(settings, name, "") if name else ""
    return (value or "").strip() or None


def _base_url(provider_key: str) -> Optional[str]:
    if provider_key == "freellmapi":
        return settings.FREELLMAPI_BASE_URL
    if provider_key == "ollama":
        return settings.OLLAMA_BASE_URL
    return None


def parse_chain(value: Optional[str] = None) -> List[FreeSlot]:
    raw_value = value if value is not None else settings.FREE_MODEL_CHAIN
    slots: List[FreeSlot] = []
    for entry in (raw_value or "").split(","):
        entry = entry.strip()
        if not entry:
            continue
        if ":" not in entry:
            raise ValidationError(
                f"Free chain entry '{entry}' must look like provider:model",
                details={"example": "openrouter:meta-llama/llama-3.3-70b-instruct:free"},
            )
        provider_key, model = entry.split(":", 1)
        provider_key, model = provider_key.strip().lower(), model.strip()
        spec = get_spec(provider_key)  # raises for an unknown provider
        policy = policy_for(provider_key)
        if policy is None:
            raise ValidationError(f"'{spec.label}' has no free-tier policy and cannot sit in the free chain")
        if settings.FREE_ONLY and not policy.is_free(model):
            raise ValidationError(
                f"'{model}' is not a free {spec.label} model",
                details={"allowed_models": policy.allowed_models_hint()},
            )
        slots.append(FreeSlot(provider_key=provider_key, model=model, priority=len(slots)))
    if not slots:
        raise ValidationError("FREE_MODEL_CHAIN is empty; configure at least one free provider")
    return slots


async def _ensure_provider(db: AsyncSession, user_id: str,
                           slot: FreeSlot) -> Tuple[Optional[AiProvider], Optional[str]]:
    spec = get_spec(slot.provider_key)
    policy = policy_for(slot.provider_key)
    api_key = _env_key(slot.provider_key)

    existing = await db.execute(
        select(AiProvider).where(
            AiProvider.user_id == user_id,
            AiProvider.provider_key == slot.provider_key,
            AiProvider.scope == "user",
        )
    )
    record = existing.scalars().first()

    if record is None:
        if policy and policy.auth_mode == AUTH_REQUIRED and not api_key:
            return None, f"{slot.provider_key}: no API key in the environment"
        record = AiProvider(
            user_id=user_id, scope="user", provider_key=slot.provider_key,
            name=f"{spec.label} (free)",
            base_url=_base_url(slot.provider_key) or spec.default_base_url,
            api_key_encrypted=get_cipher().encrypt(api_key) if api_key else None,
            api_key_hint=get_cipher().mask(api_key) if api_key else None,
            auth_type="bearer",
            extra_config={"preferred_model": slot.model, "free_slot": True},
            is_enabled=True,
        )
        db.add(record)
        await db.flush()
        return record, None

    config = dict(record.extra_config or {})
    config.update({"preferred_model": slot.model, "free_slot": True})
    record.extra_config = config
    if api_key and not record.api_key_encrypted:
        record.api_key_encrypted = get_cipher().encrypt(api_key)
        record.api_key_hint = get_cipher().mask(api_key)
    if slot.provider_key in ("freellmapi", "ollama"):
        record.base_url = _base_url(slot.provider_key) or record.base_url
    record.is_enabled = True
    await db.flush()
    return record, None


async def _settings_row(db: AsyncSession, user_id: str) -> UserAiSettings:
    result = await db.execute(select(UserAiSettings).where(UserAiSettings.user_id == user_id))
    row = result.scalar_one_or_none()
    if row is None:
        row = UserAiSettings(user_id=user_id, task_routes={}, preferences={})
        db.add(row)
        await db.flush()
    return row


async def describe_chain(db: AsyncSession, user_id: str) -> Dict[str, Any]:
    slots = parse_chain()
    described = []
    for slot in slots:
        policy = policy_for(slot.provider_key)
        spec = get_spec(slot.provider_key)
        result = await db.execute(
            select(AiProvider).where(
                AiProvider.user_id == user_id,
                AiProvider.provider_key == slot.provider_key,
                AiProvider.scope == "user",
            )
        )
        record = result.scalars().first()
        # A slot is usable if a stored key exists OR the environment supplies one.
        has_key = bool((record and record.api_key_encrypted) or _env_key(slot.provider_key))
        configured = has_key or (policy is not None and policy.auth_mode != AUTH_REQUIRED)
        described.append({
            "priority": slot.priority,
            "provider_key": slot.provider_key,
            "provider_label": spec.label,
            "model": slot.model,
            "is_free": bool(policy and policy.is_free(slot.model)),
            "auth_mode": policy.auth_mode if policy else "unknown",
            "quota_mode": policy.quota_mode if policy else "unknown",
            "configured": configured,
            "provider_id": record.id if record else None,
            "quota": quota_tracker.snapshot(slot.provider_key, slot.model, policy),
        })
    return {
        "free_only": settings.FREE_ONLY,
        "chain": described,
        "policies": [p.as_dict() for p in
                     (policy_for(k) for k in ("freellmapi", "openrouter", "opencode", "kilo", "groq", "ollama"))
                     if p],
        "ready": any(slot["configured"] for slot in described),
    }


async def apply_chain(db: AsyncSession, user_id: str) -> Dict[str, Any]:
    """Provision the chain and point every task at it."""
    slots = parse_chain()
    available: List[Tuple[FreeSlot, AiProvider]] = []
    skipped: List[Dict[str, str]] = []
    for slot in slots:
        record, reason = await _ensure_provider(db, user_id, slot)
        if record is None:
            skipped.append({"provider_key": slot.provider_key, "reason": reason or "unavailable"})
            continue
        available.append((slot, record))

    if not available:
        raise ValidationError(
            "No free provider could be configured. Add at least one API key to the environment "
            "(FREELLMAPI_API_KEY, OPENROUTER_API_KEY, GROQ_API_KEY) or start Ollama.",
            details={"skipped": skipped},
        )

    primary_slot, primary = available[0]
    fallback_ids = [record.id for _, record in available[1:]]
    routes = {
        task: {"provider_id": primary.id, "model": primary_slot.model, "fallbacks": fallback_ids}
        for task in TASKS
    }

    row = await _settings_row(db, user_id)
    row.default_provider_id = primary.id
    row.default_model_id = primary_slot.model
    row.fallback_enabled = True
    row.task_routes = routes
    await db.commit()

    return {
        "applied": True,
        "primary": {"provider_id": primary.id, "provider_key": primary_slot.provider_key,
                    "model": primary_slot.model},
        "fallbacks": [{"provider_id": record.id, "provider_key": slot.provider_key, "model": slot.model}
                      for slot, record in available[1:]],
        "skipped": skipped,
        "tasks": list(TASKS),
    }
