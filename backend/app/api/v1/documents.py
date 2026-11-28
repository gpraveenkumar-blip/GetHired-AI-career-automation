from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.errors import NotFoundError
from app.database.session import get_db
from app.models.documents import UploadedDocument
from app.models.user import User
from app.schemas.common import Page
from app.schemas.document import DocumentRead
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=Page[DocumentRead])
async def list_documents(kind: Optional[str] = None, page: int = Query(1, ge=1),
                         page_size: int = Query(20, ge=1, le=100),
                         db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)):
    conditions = [UploadedDocument.user_id == user.id]
    if kind:
        conditions.append(UploadedDocument.kind == kind)
    total = (await db.execute(select(func.count(UploadedDocument.id)).where(*conditions))).scalar_one()
    result = await db.execute(
        select(UploadedDocument).where(*conditions)
        .order_by(UploadedDocument.created_at.desc())
        .offset((page - 1) * page_size).limit(page_size)
    )
    items = [DocumentRead.model_validate(d) for d in result.scalars()]
    pages = max(1, (total + page_size - 1) // page_size)
    return Page(items=items, total=total, page=page, page_size=page_size, pages=pages)


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(document_id: str, db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user)):
    return DocumentRead.model_validate(await document_service.get_document(db, user.id, document_id))


@router.get("/{document_id}/download")
async def download_document(document_id: str, db: AsyncSession = Depends(get_db),
                            user: User = Depends(get_current_user)):
    document = await document_service.get_document(db, user.id, document_id)
    path = document_service.document_path(document)
    if not path.exists():
        raise NotFoundError("Stored file is missing")
    return FileResponse(path, filename=document.filename, media_type=document.content_type)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db),
                          user: User = Depends(get_current_user)):
    document = await document_service.get_document(db, user.id, document_id)
    path = document_service.document_path(document)
    await db.delete(document)
    await db.commit()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
    return None
