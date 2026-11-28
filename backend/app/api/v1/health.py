from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.database.session import get_db
from app.llm.router import ModelRouter
from app.models.user import User

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    database_ok = True
    try:
        await db.execute(text("SELECT 1"))
    except Exception:
        database_ok = False
    return {
        "status": "ok" if database_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENV,
        "database": "ok" if database_ok else "unavailable",
        "task_mode": settings.TASK_MODE,
    }


@router.get("/providers")
async def provider_health(db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user)) -> Dict[str, Any]:
    router_ = ModelRouter(db)
    providers: List[Dict[str, Any]] = await router_.health(user.id)
    return {
        "providers": providers,
        "healthy": sum(1 for p in providers if p["status"] == "healthy"),
        "total": len(providers),
    }
