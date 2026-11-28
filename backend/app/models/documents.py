from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UploadedDocument(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "uploaded_documents"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(300), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(300), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(default=0, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(30), default="resume", nullable=False)  # resume | job_description | other
    status: Mapped[str] = mapped_column(String(20), default="uploaded", nullable=False)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text)
    extraction: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    extraction_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(String(500))
    duplicate_of: Mapped[Optional[str]] = mapped_column(String(36))


class JobDescription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "job_descriptions"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    company: Mapped[Optional[str]] = mapped_column(String(250))
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_document_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("uploaded_documents.id", ondelete="SET NULL")
    )
    analysis: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
