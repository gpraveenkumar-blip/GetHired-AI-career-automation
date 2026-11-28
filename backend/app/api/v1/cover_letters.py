from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.database.session import get_db
from app.generation.cover_letter_pipeline import CoverLetterGenerationService
from app.models.generation import GeneratedCoverLetter
from app.models.user import User
from app.schemas.common import Page
from app.schemas.generation import CoverLetterGenerateRequest, CoverLetterRead
from app.services import profile_service

router = APIRouter(prefix="/cover-letters", tags=["cover-letters"])


@router.post("/generate", response_model=CoverLetterRead, status_code=status.HTTP_201_CREATED)
async def generate_cover_letter(payload: CoverLetterGenerateRequest, db: AsyncSession = Depends(get_db),
                                user: User = Depends(get_current_user)):
    profile = await profile_service.require_current_profile(db, user.id)
    service = CoverLetterGenerationService(db)
    row = await service.generate(user.id, profile, payload)
    return CoverLetterRead.model_validate(row)


@router.get("", response_model=Page[CoverLetterRead])
async def list_cover_letters(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                             db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    total = (await db.execute(
        select(func.count(GeneratedCoverLetter.id)).where(GeneratedCoverLetter.user_id == user.id)
    )).scalar_one()
    result = await db.execute(
        select(GeneratedCoverLetter).where(GeneratedCoverLetter.user_id == user.id)
        .order_by(GeneratedCoverLetter.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    return Page(items=[CoverLetterRead.model_validate(r) for r in result.scalars()], total=total,
                page=page, page_size=page_size, pages=max(1, (total + page_size - 1) // page_size))


@router.get("/{letter_id}", response_model=CoverLetterRead)
async def get_cover_letter(letter_id: str, db: AsyncSession = Depends(get_db),
                           user: User = Depends(get_current_user)):
    row = await db.get(GeneratedCoverLetter, letter_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Cover letter not found")
    return CoverLetterRead.model_validate(row)


@router.get("/{letter_id}/download")
async def download_cover_letter(letter_id: str, format: str = Query("pdf", pattern="^(pdf|docx)$"),
                                db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.get(GeneratedCoverLetter, letter_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Cover letter not found")
    path = row.pdf_path if format == "pdf" else row.docx_path
    if not path:
        raise NotFoundError("This file has not been rendered")
    from pathlib import Path

    file_path = Path(path)
    if not file_path.exists():
        raise NotFoundError("Rendered file is missing")
    media = "application/pdf" if format == "pdf" else \
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(file_path, filename=f"cover_letter_{row.id}.{format}", media_type=media)


@router.delete("/{letter_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cover_letter(letter_id: str, db: AsyncSession = Depends(get_db),
                              user: User = Depends(get_current_user)):
    row = await db.get(GeneratedCoverLetter, letter_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Cover letter not found")
    await db.delete(row)
    await db.commit()
    return None
