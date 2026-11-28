from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError, ValidationError
from app.database.session import get_db
from app.document_processing.job_parser import JobAnalyzer
from app.generation.matching import match_profile_to_job
from app.llm.router import ModelRouter
from app.models.documents import JobDescription
from app.models.user import User
from app.schemas.document import JobDescriptionCreate, JobDescriptionRead
from app.schemas.generation import JobAnalyzeRequest, JobMatchRequest, MatchResult
from app.services import profile_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=JobDescriptionRead, status_code=status.HTTP_201_CREATED)
async def create_job(payload: JobDescriptionCreate, db: AsyncSession = Depends(get_db),
                     user: User = Depends(get_current_user)):
    row = JobDescription(user_id=user.id, title=payload.title, company=payload.company,
                         raw_text=payload.description)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return JobDescriptionRead.model_validate(row)


@router.get("", response_model=List[JobDescriptionRead])
async def list_jobs(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    result = await db.execute(
        select(JobDescription).where(JobDescription.user_id == user.id)
        .order_by(JobDescription.created_at.desc())
    )
    return [JobDescriptionRead.model_validate(r) for r in result.scalars()]


@router.post("/analyze")
async def analyze_job(payload: JobAnalyzeRequest, db: AsyncSession = Depends(get_db),
                      user: User = Depends(get_current_user)) -> Dict[str, Any]:
    analyzer = JobAnalyzer(ModelRouter(db))
    analysis, meta = await analyzer.analyze(user.id, payload.job_title, payload.company, payload.description)

    job_id = payload.job_description_id
    if payload.save:
        if job_id:
            row = await db.get(JobDescription, job_id)
            if row is None or row.user_id != user.id:
                raise NotFoundError("Job description not found")
        else:
            row = JobDescription(user_id=user.id, title=payload.job_title or "Untitled role",
                                 company=payload.company, raw_text=payload.description)
            db.add(row)
        row.analysis = analysis.model_dump()
        await db.commit()
        await db.refresh(row)
        job_id = row.id

    return {
        "job_description_id": job_id,
        "analysis": analysis.model_dump(),
        "method": meta.get("method"),
        "provider": meta.get("provider"),
        "model": meta.get("model"),
        "warning": meta.get("warning"),
    }


@router.post("/match", response_model=MatchResult)
async def match_job(payload: JobMatchRequest, db: AsyncSession = Depends(get_db),
                    user: User = Depends(get_current_user)):
    profile = await profile_service.require_current_profile(db, user.id)

    analysis: Dict[str, Any] = {}
    description = payload.description or ""
    if payload.job_description_id:
        row = await db.get(JobDescription, payload.job_description_id)
        if row is None or row.user_id != user.id:
            raise NotFoundError("Job description not found")
        analysis = row.analysis or {}
        description = description or row.raw_text
    if not analysis:
        if len(description.strip()) < 30:
            raise ValidationError("Provide a job description or a saved job_description_id")
        analyzer = JobAnalyzer(ModelRouter(db))
        result, _ = await analyzer.analyze(user.id, None, None, description)
        analysis = result.model_dump()

    return match_profile_to_job(profile, analysis)


@router.get("/{job_id}", response_model=JobDescriptionRead)
async def get_job(job_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.get(JobDescription, job_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Job description not found")
    return JobDescriptionRead.model_validate(row)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    row = await db.get(JobDescription, job_id)
    if row is None or row.user_id != user.id:
        raise NotFoundError("Job description not found")
    await db.delete(row)
    await db.commit()
    return None
