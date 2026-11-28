from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.extraction import ExtractedResume
from app.schemas.profile import (
    CareerProfileCreate,
    CareerProfileRead,
    CareerProfileUpdate,
    ProfileExport,
    ProfileVersionSummary,
)
from app.services import profile_service

router = APIRouter(prefix="/profile", tags=["profile"])


@router.post("", response_model=CareerProfileRead, status_code=status.HTTP_201_CREATED)
async def create_profile(payload: CareerProfileCreate, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    return await profile_service.save_profile(db, user.id, payload)


@router.get("", response_model=CareerProfileRead)
async def get_profile(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return await profile_service.require_current_profile(db, user.id)


@router.put("", response_model=CareerProfileRead)
async def update_profile(payload: CareerProfileUpdate, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    return await profile_service.save_profile(db, user.id, payload)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    await profile_service.delete_profiles(db, user.id)
    return None


@router.get("/versions", response_model=List[ProfileVersionSummary])
async def profile_versions(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    return [ProfileVersionSummary.model_validate(v) for v in await profile_service.list_versions(db, user.id)]


@router.post("/versions/{version_id}/restore", response_model=CareerProfileRead)
async def restore(version_id: str, db: AsyncSession = Depends(get_db),
                  user: User = Depends(get_current_user)):
    return await profile_service.restore_version(db, user.id, version_id)


@router.get("/export", response_model=ProfileExport)
async def export_profile(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    profile = await profile_service.require_current_profile(db, user.id)
    return ProfileExport(exported_at=datetime.now(timezone.utc),
                         profile=CareerProfileRead.model_validate(profile))


@router.post("/import", response_model=CareerProfileRead, status_code=status.HTTP_201_CREATED)
async def import_profile(payload: ExtractedResume, db: AsyncSession = Depends(get_db),
                         user: User = Depends(get_current_user)):
    """Confirm an extraction preview and turn it into the career profile."""
    data = payload.model_dump()
    data.pop("confidence", None)
    data["experience_level"] = data.get("experience_level") or (
        "experienced" if data.get("experiences") else "fresher")
    return await profile_service.save_profile(db, user.id, CareerProfileCreate(**data))
