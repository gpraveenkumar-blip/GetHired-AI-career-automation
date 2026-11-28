from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.errors import ValidationError
from app.database.session import get_db
from app.models.user import User
from app.schemas.document import DocumentRead, DocumentStatus, UploadResponse
from app.services import document_service

router = APIRouter(prefix="/upload", tags=["upload"])


async def _read_limited(file: UploadFile) -> bytes:
    limit = settings.max_upload_bytes
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise ValidationError(f"File is larger than the {settings.MAX_UPLOAD_MB} MB limit")
    return content


async def _handle_upload(file: UploadFile, kind: str, db: AsyncSession, user_id: str) -> UploadResponse:
    content = await _read_limited(file)
    document, duplicate = await document_service.save_document(
        db, user_id, filename=file.filename or "upload", content_type=file.content_type or "",
        content=content, kind=kind,
    )
    if duplicate:
        return UploadResponse(
            document=DocumentRead.model_validate(document), task_id=None,
            message="This file was already uploaded; returning the existing document.",
        )
    if kind == "resume":
        await document_service.run_extraction(db, document)
        message = "Resume processed. Review the extracted fields before importing them into your profile."
    else:
        message = "Document uploaded."
    return UploadResponse(document=DocumentRead.model_validate(document), task_id=document.id,
                          message=message)


@router.post("/resume", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(file: UploadFile = File(...), db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    return await _handle_upload(file, "resume", db, user.id)


@router.post("/job-description", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_job_description(file: UploadFile = File(...), db: AsyncSession = Depends(get_db),
                                 user: User = Depends(get_current_user)):
    return await _handle_upload(file, "job_description", db, user.id)


@router.post("/text", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_text(text: str = Form(...), kind: str = Form("resume"),
                      db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    if len(text.strip()) < 30:
        raise ValidationError("Paste at least 30 characters of text")
    payload = text.encode("utf-8")
    document, duplicate = await document_service.save_document(
        db, user.id, filename="pasted.txt", content_type="text/plain", content=payload, kind=kind,
    )
    if not duplicate and kind == "resume":
        await document_service.run_extraction(db, document)
    return UploadResponse(document=DocumentRead.model_validate(document), task_id=document.id,
                          message="Text processed." if not duplicate else "Identical text already exists.")


@router.get("/{document_id}/status", response_model=DocumentStatus)
async def upload_status(document_id: str, db: AsyncSession = Depends(get_db),
                        user: User = Depends(get_current_user)):
    document = await document_service.get_document(db, user.id, document_id)
    progress = {"uploaded": 10, "processing": 50, "extracted": 100, "failed": 100}.get(document.status, 0)
    return DocumentStatus(
        id=document.id, status=document.status, progress=progress,
        extraction_confidence=document.extraction_confidence,
        error_message=document.error_message,
        extraction=document.extraction or {},
    )
