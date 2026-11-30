"""Estimated ATS compatibility scoring and original-vs-tailored comparison."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.ats import AtsCompareRequest, AtsCompareResponse, AtsScoreRequest, AtsScoreResponse
from app.services import ats_service

router = APIRouter(prefix="/ats", tags=["ats"])


@router.post("/score", response_model=AtsScoreResponse)
async def score_resume(payload: AtsScoreRequest, db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user)):
    """Score one resume against one job description. Deterministic rules, no LLM."""
    analysis = await ats_service.resolve_analysis(
        db, user.id, job_description_id=payload.job_description_id, description=payload.description)
    result = await ats_service.score(
        db, user.id, analysis=analysis, resume_id=payload.resume_id,
        document_id=payload.document_id, text=payload.text)
    return AtsScoreResponse(**result)


@router.post("/compare", response_model=AtsCompareResponse)
async def compare(payload: AtsCompareRequest, db: AsyncSession = Depends(get_db),
                  user: User = Depends(get_current_user)):
    """Score the original and the tailored resume against the same posting."""
    analysis = await ats_service.resolve_analysis(
        db, user.id, job_description_id=payload.job_description_id, description=payload.description)
    result = await ats_service.compare(
        db, user.id, analysis=analysis,
        original_resume_id=payload.original_resume_id,
        original_document_id=payload.original_document_id,
        original_text=payload.original_text,
        tailored_resume_id=payload.tailored_resume_id)
    return AtsCompareResponse(**result)
