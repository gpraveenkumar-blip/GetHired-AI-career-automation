"""Free-model pool endpoints: inspect and apply the configured chain."""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.llm.free_pool import apply_chain, describe_chain
from app.models.user import User
from app.services.history import audit

router = APIRouter(prefix="/free-models", tags=["free-models"])


@router.get("")
async def get_free_models(db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """The effective chain, each slot's policy, configuration state and quota."""
    return await describe_chain(db, user.id)


@router.post("/apply")
async def apply_free_models(request: Request, db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Provision every slot in FREE_MODEL_CHAIN and point all tasks at the chain."""
    report = await apply_chain(db, user.id)
    await audit(db, user_id=user.id, action="free_models.apply", resource_type="user_ai_settings",
                resource_id=user.id, ip_address=request.client.host if request.client else None,
                meta={"primary": report.get("primary", {}).get("provider_key")})
    return report
