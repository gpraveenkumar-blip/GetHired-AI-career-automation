from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy import ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class GeneratedResume(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generated_resumes"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str] = mapped_column(ForeignKey("career_profiles.id", ondelete="CASCADE"), nullable=False)
    job_description_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    role_type: Mapped[str] = mapped_column(String(60), default="software_engineer", nullable=False)
    provider_key: Mapped[Optional[str]] = mapped_column(String(60))
    model_id: Mapped[Optional[str]] = mapped_column(String(200))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(40))
    content: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    pdf_path: Mapped[Optional[str]] = mapped_column(String(500))
    docx_path: Mapped[Optional[str]] = mapped_column(String(500))
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="completed", nullable=False)


class GeneratedCoverLetter(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generated_cover_letters"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str] = mapped_column(ForeignKey("career_profiles.id", ondelete="CASCADE"), nullable=False)
    job_description_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="SET NULL")
    )
    resume_id: Mapped[Optional[str]] = mapped_column(ForeignKey("generated_resumes.id", ondelete="SET NULL"))
    company: Mapped[str] = mapped_column(String(250), nullable=False)
    job_title: Mapped[str] = mapped_column(String(250), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_key: Mapped[Optional[str]] = mapped_column(String(60))
    model_id: Mapped[Optional[str]] = mapped_column(String(200))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(40))
    pdf_path: Mapped[Optional[str]] = mapped_column(String(500))
    docx_path: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="completed", nullable=False)


class GeneratedPortfolio(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generated_portfolios"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    profile_id: Mapped[str] = mapped_column(ForeignKey("career_profiles.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    template: Mapped[str] = mapped_column(String(60), default="minimal", nullable=False)
    content: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_key: Mapped[Optional[str]] = mapped_column(String(60))
    model_id: Mapped[Optional[str]] = mapped_column(String(200))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(40))
    html_path: Mapped[Optional[str]] = mapped_column(String(500))
    zip_path: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default="completed", nullable=False)


class GenerationHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "generation_history"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    asset_type: Mapped[str] = mapped_column(String(40), nullable=False)  # resume|cover_letter|portfolio|job_analysis
    asset_id: Mapped[Optional[str]] = mapped_column(String(36), index=True)
    task: Mapped[Optional[str]] = mapped_column(String(60))
    provider_key: Mapped[Optional[str]] = mapped_column(String(60))
    model_id: Mapped[Optional[str]] = mapped_column(String(200))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="success", nullable=False)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer)
    error: Mapped[Optional[str]] = mapped_column(String(500))


class BackgroundTask(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "background_tasks"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    task_type: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error: Mapped[Optional[str]] = mapped_column(String(1000))
    external_id: Mapped[Optional[str]] = mapped_column(String(120))
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class TailoringProposal(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A proposed resume rewrite awaiting explicit user approval."""

    __tablename__ = "tailoring_proposals"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    job_description_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("job_descriptions.id", ondelete="SET NULL")
    )
    base_resume_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("generated_resumes.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    provider_key: Mapped[Optional[str]] = mapped_column(String(60))
    model_id: Mapped[Optional[str]] = mapped_column(String(200))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(40))
    applied_resume_id: Mapped[Optional[str]] = mapped_column(String(36))
