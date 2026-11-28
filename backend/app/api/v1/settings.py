from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.llm.free_tiers import assert_model_allowed
from app.llm.manager import ProviderManager
from app.generation.renderers.templates import TEMPLATES, get_template
from app.llm.router import TASKS, set_task_route
from app.models.user import User
from app.schemas.generation import TemplatePreference
from app.schemas.provider import AiSettingsRead, AiSettingsUpdate, TaskRoute

router = APIRouter(prefix="/settings", tags=["settings"])


def _read(row) -> AiSettingsRead:
    return AiSettingsRead(
        default_provider_id=row.default_provider_id,
        default_model_id=row.default_model_id,
        fallback_enabled=row.fallback_enabled,
        use_app_credentials=row.use_app_credentials,
        task_routes=row.task_routes or {},
    )


@router.get("/ai", response_model=AiSettingsRead)
async def get_ai_settings(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    return _read(await manager.get_settings(user.id))


@router.put("/ai", response_model=AiSettingsRead)
async def update_ai_settings(payload: AiSettingsUpdate, db: AsyncSession = Depends(get_db),
                             user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    row = await manager.get_settings(user.id)
    if payload.default_provider_id is not None:
        if payload.default_provider_id:
            await manager.get_provider(payload.default_provider_id, user.id)
        row.default_provider_id = payload.default_provider_id or None
    if payload.default_model_id is not None:
        row.default_model_id = payload.default_model_id or None
    if payload.fallback_enabled is not None:
        row.fallback_enabled = payload.fallback_enabled
    if payload.use_app_credentials is not None:
        row.use_app_credentials = payload.use_app_credentials
    if payload.task_routes is not None:
        routes = {}
        for task, route in payload.task_routes.items():
            if task not in TASKS:
                continue
            provider = None
            if route.provider_id:
                provider = await manager.get_provider(route.provider_id, user.id)
            assert_model_allowed(provider.provider_key if provider else None, route.model)
            routes[task] = route.model_dump()
        row.task_routes = routes
    await db.commit()
    await db.refresh(row)
    return _read(row)


@router.put("/ai/tasks/{task}", response_model=AiSettingsRead)
async def set_route(task: str, payload: TaskRoute, db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    provider = None
    if payload.provider_id:
        provider = await manager.get_provider(payload.provider_id, user.id)
    assert_model_allowed(provider.provider_key if provider else None, payload.model)
    for fallback_id in payload.fallbacks:
        await manager.get_provider(fallback_id, user.id)
    row = await set_task_route(db, user.id, task, payload)
    return _read(row)


@router.put("/resume-template")
async def set_resume_template(payload: TemplatePreference, db: AsyncSession = Depends(get_db),
                              user: User = Depends(get_current_user)):
    """Pin the resume design used when a request does not specify one."""
    if payload.template not in TEMPLATES:
        from app.core.errors import ValidationError

        raise ValidationError(f"Unknown resume template '{payload.template}'",
                              details={"supported": sorted(TEMPLATES)})
    manager = ProviderManager(db)
    row = await manager.get_settings(user.id)
    prefs = dict(row.preferences or {})
    prefs["resume_template"] = payload.template
    row.preferences = prefs
    await db.commit()
    return {"template": get_template(payload.template).as_dict()}
