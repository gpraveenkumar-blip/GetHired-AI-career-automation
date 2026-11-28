"""Document upload, storage, extraction orchestration."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.document_processing.resume_extractor import ResumeExtractor
from app.document_processing.upload import extract_text, sha256_of, store_upload
from app.document_processing.validators import validate_upload
from app.llm.router import ModelRouter
from app.models.documents import UploadedDocument

logger = logging.getLogger("gethired.documents")


async def save_document(db: AsyncSession, user_id: str, *, filename: str, content_type: str,
                        content: bytes, kind: str) -> tuple[UploadedDocument, bool]:
    """Returns (document, is_duplicate)."""
    upload = validate_upload(filename, content_type, content)
    digest = sha256_of(content)

    existing = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.user_id == user_id,
            UploadedDocument.sha256 == digest,
            UploadedDocument.kind == kind,
        )
    )
    duplicate = existing.scalars().first()
    if duplicate is not None:
        return duplicate, True

    stored_name, path = store_upload(user_id, upload)
    document = UploadedDocument(
        user_id=user_id,
        filename=upload.filename,
        stored_name=stored_name,
        content_type=upload.content_type,
        size_bytes=upload.size,
        sha256=digest,
        kind=kind,
        status="processing",
    )
    db.add(document)
    await db.commit()
    await db.refresh(document)

    try:
        document.extracted_text = extract_text(upload)
    except Exception as exc:
        document.status = "failed"
        document.error_message = str(getattr(exc, "message", exc))[:500]
        await db.commit()
        raise
    await db.commit()
    return document, False


async def run_extraction(db: AsyncSession, document: UploadedDocument) -> UploadedDocument:
    if not document.extracted_text:
        document.status = "failed"
        document.error_message = "No text available for extraction"
        await db.commit()
        return document
    try:
        extractor = ResumeExtractor(ModelRouter(db))
        extracted, meta = await extractor.extract(
            document.extracted_text, user_id=document.user_id, use_llm=document.kind == "resume"
        )
        document.extraction = {**extracted.model_dump(), "_meta": meta}
        document.extraction_confidence = extracted.confidence
        document.status = "extracted"
        document.error_message = meta.get("warning")
    except Exception as exc:  # extraction never leaves a stuck row
        logger.warning("extraction failed: %s", exc.__class__.__name__)
        document.status = "failed"
        document.error_message = "Extraction failed. You can still edit your profile manually."
    await db.commit()
    await db.refresh(document)
    return document


async def get_document(db: AsyncSession, user_id: str, document_id: str) -> UploadedDocument:
    row = await db.get(UploadedDocument, document_id)
    if row is None or row.user_id != user_id:
        raise NotFoundError("Document not found")
    return row


def document_path(document: UploadedDocument) -> Path:
    from app.core.config import settings

    return settings.storage_path / "uploads" / document.user_id / document.stored_name
