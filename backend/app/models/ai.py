from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AiProvider(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """A configured provider credential.

    scope='user'  -> the user's own API key (encrypted with Fernet).
    scope='app'   -> application-managed credential, usable by every user.
    """

    __tablename__ = "ai_providers"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_provider_user_name"),)

    user_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    scope: Mapped[str] = mapped_column(String(10), default="user", nullable=False)
    provider_key: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[Optional[str]] = mapped_column(String(500))
    api_key_encrypted: Mapped[Optional[str]] = mapped_column(Text)
    api_key_hint: Mapped[Optional[str]] = mapped_column(String(40))
    auth_type: Mapped[str] = mapped_column(String(30), default="bearer", nullable=False)
    auth_header: Mapped[Optional[str]] = mapped_column(String(80))
    extra_headers: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    extra_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    last_test_ok: Mapped[Optional[bool]] = mapped_column(Boolean)
    last_test_message: Mapped[Optional[str]] = mapped_column(String(500))

    models: Mapped[list["AiModel"]] = relationship(
        back_populates="provider", cascade="all, delete-orphan", lazy="selectin"
    )


class AiModel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_models"
    __table_args__ = (UniqueConstraint("provider_id", "model_id", name="uq_model_provider_model"),)

    provider_id: Mapped[str] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_id: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(200))
    context_window: Mapped[Optional[int]] = mapped_column(Integer)
    capabilities: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    raw: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    provider: Mapped["AiProvider"] = relationship(back_populates="models")


class UserAiSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "user_ai_settings"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    default_provider_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True
    )
    default_model_id: Mapped[Optional[str]] = mapped_column(String(200))
    fallback_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    use_app_credentials: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # {"resume": {"provider_id": "...", "model": "...", "fallbacks": ["...", "..."]}, ...}
    task_routes: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    preferences: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
