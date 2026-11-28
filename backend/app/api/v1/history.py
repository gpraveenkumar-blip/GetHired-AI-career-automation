from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.generation import GenerationHistory
from app.models.user import User
from app.schemas.common import Page
from app.schemas.generation import GenerationHistoryRead

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=Page[GenerationHistoryRead])
async def generation_history(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                             db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    total = (await db.execute(
        select(func.count(GenerationHistory.id)).where(GenerationHistory.user_id == user.id)
    )).scalar_one()
    result = await db.execute(
        select(GenerationHistory).where(GenerationHistory.user_id == user.id)
        .order_by(GenerationHistory.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    return Page(items=[GenerationHistoryRead.model_validate(r) for r in result.scalars()], total=total,
                page=page, page_size=page_size, pages=max(1, (total + page_size - 1) // page_size))
