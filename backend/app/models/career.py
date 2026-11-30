from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CareerProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "career_profiles"
    __table_args__ = (UniqueConstraint("user_id", "version", name="uq_profile_user_version"),)

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    full_name: Mapped[Optional[str]] = mapped_column(String(200))
    email: Mapped[Optional[str]] = mapped_column(String(320))
    phone: Mapped[Optional[str]] = mapped_column(String(50))
    location: Mapped[Optional[str]] = mapped_column(String(200))
    linkedin: Mapped[Optional[str]] = mapped_column(String(300))
    github: Mapped[Optional[str]] = mapped_column(String(300))
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(300))
    social_links: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    headline: Mapped[Optional[str]] = mapped_column(String(250))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    career_objective: Mapped[Optional[str]] = mapped_column(Text)
    technical_skills: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    soft_skills: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    achievements: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    workshops_presentations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    extracurricular: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    target_roles: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    experience_level: Mapped[Optional[str]] = mapped_column(String(30))  # fresher | experienced

    user: Mapped["User"] = relationship(back_populates="profile")  # noqa: F821
    education: Mapped[List["Education"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin",
        order_by="Education.start_date.desc()",
    )
    experiences: Mapped[List["Experience"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin",
        order_by="Experience.start_date.desc()",
    )
    projects: Mapped[List["Project"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    certifications: Mapped[List["Certification"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )


class Education(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "education"

    profile_id: Mapped[str] = mapped_column(
        ForeignKey("career_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    institution: Mapped[str] = mapped_column(String(250), nullable=False)
    degree: Mapped[Optional[str]] = mapped_column(String(200))
    field_of_study: Mapped[Optional[str]] = mapped_column(String(200))
    start_date: Mapped[Optional[str]] = mapped_column(String(20))
    end_date: Mapped[Optional[str]] = mapped_column(String(20))
    grade: Mapped[Optional[str]] = mapped_column(String(50))
    location: Mapped[Optional[str]] = mapped_column(String(200))
    details: Mapped[Optional[str]] = mapped_column(Text)

    profile: Mapped["CareerProfile"] = relationship(back_populates="education")


class Experience(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "experience"

    profile_id: Mapped[str] = mapped_column(
        ForeignKey("career_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), default="work", nullable=False)  # work | internship
    company: Mapped[str] = mapped_column(String(250), nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(200))
    start_date: Mapped[Optional[str]] = mapped_column(String(20))
    end_date: Mapped[Optional[str]] = mapped_column(String(20))
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    highlights: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    technologies: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    profile: Mapped["CareerProfile"] = relationship(back_populates="experiences")


class Project(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "projects"

    profile_id: Mapped[str] = mapped_column(
        ForeignKey("career_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    role: Mapped[Optional[str]] = mapped_column(String(160))
    description: Mapped[Optional[str]] = mapped_column(Text)
    highlights: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    technologies: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    link: Mapped[Optional[str]] = mapped_column(String(400))
    start_date: Mapped[Optional[str]] = mapped_column(String(20))
    end_date: Mapped[Optional[str]] = mapped_column(String(20))

    profile: Mapped["CareerProfile"] = relationship(back_populates="projects")


class Certification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "certifications"

    profile_id: Mapped[str] = mapped_column(
        ForeignKey("career_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    issuer: Mapped[Optional[str]] = mapped_column(String(250))
    issue_date: Mapped[Optional[str]] = mapped_column(String(20))
    credential_id: Mapped[Optional[str]] = mapped_column(String(120))
    link: Mapped[Optional[str]] = mapped_column(String(400))

    profile: Mapped["CareerProfile"] = relationship(back_populates="certifications")
