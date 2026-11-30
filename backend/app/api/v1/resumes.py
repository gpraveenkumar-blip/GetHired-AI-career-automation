from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError, ValidationError
from app.database.session import get_db
from app.generation.resume_pipeline import ResumeGenerationService
from app.models.generation import GeneratedResume
from app.models.user import User
from app.schemas.common import Page
from app.generation.renderers.templates import list_templates
from app.schemas.generation import ResumeGenerateRequest, ResumeRead, ResumeTemplateRead
from app.schemas.tailoring import (
    TailorApproveRequest, TailorApproveResponse, TailorPlanRequest, TailorProposalRead,
)
from app.services import profile_service, tailoring

router = APIRouter(prefix="/resumes", tags=["resumes"])


@router.post("/generate", response_model=ResumeRead, status_code=status.HTTP_201_CREATED)
async def generate_resume(payload: ResumeGenerateRequest, db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user)):
    profile = await profile_service.require_current_profile(db, user.id)
    has_material = any((profile.experiences, profile.projects, profile.education,
                        profile.technical_skills, profile.soft_skills, profile.certifications,
                        profile.achievements, profile.workshops_presentations, profile.extracurricular))
    if not has_material:
        raise ValidationError(
            "Add education, skills, certifications, projects, achievements or experience to your Career Profile before generating a resume."
        )
    service = ResumeGenerationService(db)
    row = await service.generate(user.id, profile, payload)
    return ResumeRead.model_validate(row)


@router.get("", response_model=Page[ResumeRead])
async def list_resumes(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                       db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    total = (await db.execute(
        select(func.count(GeneratedResume.id)).where(GeneratedResume.user_id == user.id)
    )).scalar_one()
    result = await db.execute(
        select(GeneratedResume).where(GeneratedResume.user_id == user.id)
        .order_by(GeneratedResume.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    return Page(items=[ResumeRead.model_validate(r) for r in result.scalars()], total=total,
                page=page, page_size=page_size, pages=max(1, (total + page_size - 1) // page_size))


@router.get("/templates", response_model=List[ResumeTemplateRead])
async def resume_templates():
    return [ResumeTemplateRead(**item) for item in list_templates()]


@router.post("/tailor/plan", response_model=TailorProposalRead, status_code=status.HTTP_201_CREATED)
async def tailor_plan(payload: TailorPlanRequest, db: AsyncSession = Depends(get_db),
                      user: User = Depends(get_current_user)):
    """Propose a tailored rewrite. Nothing is saved as a resume until approved."""
    return await tailoring.plan(db, user.id, payload)


@router.get("/tailor/{proposal_id}", response_model=TailorProposalRead)
async def get_tailor_proposal(proposal_id: str, db: AsyncSession = Depends(get_db),
                              user: User = Depends(get_current_user)):
    return tailoring.to_read(await tailoring.get(db, user.id, proposal_id))


@router.post("/tailor/{proposal_id}/approve", response_model=TailorApproveResponse)
async def approve_tailor_proposal(proposal_id: str, payload: TailorApproveRequest,
                                  db: AsyncSession = Depends(get_db),
                                  user: User = Depends(get_current_user)):
    """Apply only the approved sections and save the resume as a new version."""
    return TailorApproveResponse(**await tailoring.approve(db, user.id, proposal_id, payload))


@router.post("/tailor/{proposal_id}/reject", response_model=TailorProposalRead)
async def reject_tailor_proposal(proposal_id: str, db: AsyncSession = Depends(get_db),
                                 user: User = Depends(get_current_user)):
    return await tailoring.reject(db, user.id, proposal_id)


@router.get("/{resume_id}", response_model=ResumeRead)
async def get_resume(resume_id: str, db: AsyncSession = Depends(get_db),
                     user: User = Depends(get_current_user)):
    row = await db.get(GeneratedResume, resume_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Resume not found")
    return ResumeRead.model_validate(row)


@router.get("/{resume_id}/download")
async def download_resume(resume_id: str, format: str = Query("pdf", pattern="^(pdf|docx)$"),
                          db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.get(GeneratedResume, resume_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Resume not found")
    path = row.pdf_path if format == "pdf" else row.docx_path
    if not path:
        raise NotFoundError("This file has not been rendered")
    from pathlib import Path

    file_path = Path(path)
    if not file_path.exists():
        raise NotFoundError("Rendered file is missing")
    media = "application/pdf" if format == "pdf" else \
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(file_path, filename=f"resume_{row.id}.{format}", media_type=media)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(resume_id: str, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    row = await db.get(GeneratedResume, resume_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Resume not found")
    await db.delete(row)
    await db.commit()
    return None
