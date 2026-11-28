"""Generation history + audit logging helpers."""
from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.generation import GenerationHistory


async def record_generation(
    session: AsyncSession,
    *,
    user_id: str,
    asset_type: str,
    asset_id: Optional[str],
    task: Optional[str] = None,
    provider_key: Optional[str] = None,
    model_id: Optional[str] = None,
    prompt_version: Optional[str] = None,
    status: str = "success",
    latency_ms: Optional[int] = None,
    prompt_tokens: Optional[int] = None,
    completion_tokens: Optional[int] = None,
    error: Optional[str] = None,
) -> GenerationHistory:
    row = GenerationHistory(
        user_id=user_id, asset_type=asset_type, asset_id=asset_id, task=task,
        provider_key=provider_key, model_id=model_id, prompt_version=prompt_version,
        status=status, latency_ms=latency_ms, prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens, error=(error or "")[:500] or None,
    )
    session.add(row)
    await session.commit()
    return row


async def audit(session: AsyncSession, *, user_id: Optional[str], action: str,
                resource_type: Optional[str] = None, resource_id: Optional[str] = None,
                ip_address: Optional[str] = None, meta: Optional[Dict[str, Any]] = None) -> None:
    session.add(AuditLog(user_id=user_id, action=action, resource_type=resource_type,
                         resource_id=resource_id, ip_address=ip_address, meta=meta or {}))
    await session.commit()
