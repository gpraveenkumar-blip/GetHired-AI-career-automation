from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    content_type: str
    size_bytes: int
    kind: str
    status: str
    extraction_confidence: float
    duplicate_of: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime


class DocumentStatus(BaseModel):
    id: str
    status: str
    progress: int = 0
    extraction_confidence: float = 0.0
    error_message: Optional[str] = None
    extraction: Dict[str, Any] = {}


class UploadResponse(BaseModel):
    document: DocumentRead
    task_id: Optional[str] = None
    message: str


class JobDescriptionCreate(BaseModel):
    title: str
    company: Optional[str] = None
    description: str


class JobDescriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    company: Optional[str] = None
    raw_text: str
    analysis: Dict[str, Any] = {}
    created_at: datetime
