from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.llm.manager import ProviderManager
from app.models.ai import AiModel, AiProvider
from app.models.user import User
from app.schemas.provider import AiModelRead

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=List[AiModelRead])
async def list_models(provider_id: Optional[str] = None, db: AsyncSession = Depends(get_db),
                      user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    providers = await manager.list_providers(user.id)
    ids = [p.id for p in providers]
    if provider_id:
        if provider_id not in ids:
            return []
        ids = [provider_id]
    if not ids:
        return []
    result = await db.execute(
        select(AiModel).where(AiModel.provider_id.in_(ids), AiModel.is_available.is_(True))
        .order_by(AiModel.model_id)
    )
    return [AiModelRead.model_validate(m) for m in result.scalars()]


@router.post("/refresh", response_model=List[AiModelRead])
async def refresh_models(provider_id: Optional[str] = None, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    providers = await manager.list_providers(user.id)
    if provider_id:
        providers = [p for p in providers if p.id == provider_id]
    refreshed = []
    for provider in providers:
        if provider.scope == "app" and provider.user_id is None:
            continue  # app-wide refresh is an admin operation
        try:
            refreshed.extend(await manager.refresh_models(provider))
        except Exception:
            continue
    return [AiModelRead.model_validate(m) for m in refreshed]
