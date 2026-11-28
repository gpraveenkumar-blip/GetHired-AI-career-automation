"""Task handlers shared by the eager runner and the ARQ worker."""
from __future__ import annotations

from typing import Any, Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.generation import BackgroundTask


async def extract_document(db: AsyncSession, task: BackgroundTask) -> None:
    from app.services import document_service

    document = await document_service.get_document(db, task.user_id, task.payload.get("document_id", ""))
    task.progress = 40
    await db.commit()
    await document_service.run_extraction(db, document)
    task.result = {"document_id": document.id, "status": document.status,
                   "confidence": document.extraction_confidence}


async def generate_resume(db: AsyncSession, task: BackgroundTask) -> None:
    from app.generation.resume_pipeline import ResumeGenerationService
    from app.schemas.generation import ResumeGenerateRequest
    from app.services import profile_service

    profile = await profile_service.require_current_profile(db, task.user_id)
    request = ResumeGenerateRequest(**task.payload.get("request", {}))
    task.progress = 40
    await db.commit()
    row = await ResumeGenerationService(db).generate(task.user_id, profile, request)
    task.result = {"resume_id": row.id}


async def generate_portfolio(db: AsyncSession, task: BackgroundTask) -> None:
    from app.generation.portfolio_pipeline import PortfolioGenerationService
    from app.schemas.generation import PortfolioGenerateRequest
    from app.services import profile_service

    profile = await profile_service.require_current_profile(db, task.user_id)
    request = PortfolioGenerateRequest(**task.payload.get("request", {}))
    row = await PortfolioGenerationService(db).generate(task.user_id, profile, request)
    task.result = {"portfolio_id": row.id}


HANDLERS: Dict[str, Any] = {
    "extract_document": extract_document,
    "generate_resume": generate_resume,
    "generate_portfolio": generate_portfolio,
}


def get_handler(task_type: str):
    handler = HANDLERS.get(task_type)
    if handler is None:
        raise ValueError(f"Unknown task type '{task_type}'")
    return handler
