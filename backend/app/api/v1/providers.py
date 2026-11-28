from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.errors import PermissionDeniedError
from app.database.session import get_db
from app.llm.manager import ProviderManager
from app.llm.registry import public_catalog
from app.models.user import User
from app.schemas.provider import (
    AiModelRead,
    ApiKeyUpdate,
    ProviderCatalogEntry,
    ProviderCreate,
    ProviderRead,
    ProviderTestResult,
    ProviderUpdate,
)
from app.services.history import audit

router = APIRouter(prefix="/providers", tags=["providers"])


def _read(record) -> ProviderRead:
    """Serialize a provider without ever exposing the credential."""
    data = ProviderRead.model_validate(record)
    return data


@router.get("/catalog", response_model=List[ProviderCatalogEntry])
async def provider_catalog():
    return [ProviderCatalogEntry(**entry) for entry in public_catalog()]


@router.post("", response_model=ProviderRead, status_code=status.HTTP_201_CREATED)
async def create_provider(
    payload: ProviderCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    manager = ProviderManager(db)
    record = await manager.create_provider(user.id, payload, scope="user")
    await audit(db, user_id=user.id, action="provider.create", resource_type="ai_provider",
                resource_id=record.id, ip_address=request.client.host if request.client else None,
                meta={"provider_key": record.provider_key})
    return _read(record)


@router.get("", response_model=List[ProviderRead])
async def list_providers(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    records = await manager.list_providers(user.id)
    return [_read(r) for r in records]


@router.get("/{provider_id}", response_model=ProviderRead)
async def get_provider(provider_id: str, db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    return _read(await manager.get_provider(provider_id, user.id))


@router.put("/{provider_id}", response_model=ProviderRead)
async def update_provider(provider_id: str, payload: ProviderUpdate, request: Request,
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    if record.scope == "app":
        raise PermissionDeniedError("Application-managed providers can only be changed by an administrator")
    updated = await manager.update_provider(record, payload)
    await audit(db, user_id=user.id, action="provider.update", resource_type="ai_provider",
                resource_id=record.id, ip_address=request.client.host if request.client else None)
    return _read(updated)


@router.put("/{provider_id}/api-key", response_model=ProviderRead)
async def replace_api_key(provider_id: str, payload: ApiKeyUpdate, request: Request,
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    if record.scope == "app":
        raise PermissionDeniedError("Application-managed providers can only be changed by an administrator")
    updated = await manager.replace_api_key(record, payload.api_key)
    await audit(db, user_id=user.id, action="provider.key_replace", resource_type="ai_provider",
                resource_id=record.id, ip_address=request.client.host if request.client else None,
                meta={"cleared": payload.api_key is None})
    return _read(updated)


@router.post("/{provider_id}/rotate-key", response_model=ProviderRead)
async def rotate_credential(provider_id: str, db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    if record.scope == "app":
        raise PermissionDeniedError("Application-managed providers can only be changed by an administrator")
    return _read(await manager.rotate_credential(record))


@router.post("/{provider_id}/test", response_model=ProviderTestResult)
async def test_connection(provider_id: str, deep: bool = False,
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    result = await manager.test_connection(record, deep=deep)
    return ProviderTestResult(**result.model_dump())


@router.get("/{provider_id}/models", response_model=List[AiModelRead])
async def provider_models(provider_id: str, refresh: bool = False,
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    if refresh:
        models = await manager.refresh_models(record)
    else:
        models = record.models
        if not models:
            models = await manager.refresh_models(record)
    return [AiModelRead.model_validate(m) for m in models]


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(provider_id: str, request: Request, db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user)):
    manager = ProviderManager(db)
    record = await manager.get_provider(provider_id, user.id)
    if record.scope == "app":
        raise PermissionDeniedError("Application-managed providers can only be removed by an administrator")
    await manager.delete_provider(record)
    await audit(db, user_id=user.id, action="provider.delete", resource_type="ai_provider",
                resource_id=provider_id, ip_address=request.client.host if request.client else None)
    return None


@router.post("/app", response_model=ProviderRead, status_code=status.HTTP_201_CREATED)
async def create_app_provider(payload: ProviderCreate, db: AsyncSession = Depends(get_db),
                              user: User = Depends(get_current_user)):
    """Application-managed credentials (administrators only)."""
    if not user.is_superuser:
        raise PermissionDeniedError("Administrator access required")
    manager = ProviderManager(db)
    record = await manager.create_provider(None, payload, scope="app")
    return _read(record)
