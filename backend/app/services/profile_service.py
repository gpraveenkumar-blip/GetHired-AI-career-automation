"""Career profile persistence with versioning."""
from __future__ import annotations

from typing import Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.models.career import CareerProfile, Certification, Education, Experience, Project
from app.schemas.profile import CareerProfileCreate


async def get_current_profile(db: AsyncSession, user_id: str) -> Optional[CareerProfile]:
    result = await db.execute(
        select(CareerProfile).where(CareerProfile.user_id == user_id, CareerProfile.is_current.is_(True))
    )
    return result.scalars().first()


async def require_current_profile(db: AsyncSession, user_id: str) -> CareerProfile:
    profile = await get_current_profile(db, user_id)
    if profile is None:
        raise NotFoundError("No career profile yet. Create one or import your resume first.")
    return profile


async def list_versions(db: AsyncSession, user_id: str) -> Sequence[CareerProfile]:
    result = await db.execute(
        select(CareerProfile).where(CareerProfile.user_id == user_id).order_by(CareerProfile.version.desc())
    )
    return result.scalars().all()


async def _next_version(db: AsyncSession, user_id: str) -> int:
    current = (await db.execute(
        select(func.max(CareerProfile.version)).where(CareerProfile.user_id == user_id)
    )).scalar()
    return (current or 0) + 1


def _build_children(profile: CareerProfile, data: CareerProfileCreate) -> None:
    profile.education = [Education(**item.model_dump()) for item in data.education]
    profile.experiences = [Experience(**item.model_dump()) for item in data.experiences]
    profile.projects = [Project(**item.model_dump()) for item in data.projects]
    profile.certifications = [Certification(**item.model_dump()) for item in data.certifications]


async def save_profile(db: AsyncSession, user_id: str, data: CareerProfileCreate,
                       *, versioned: bool = True) -> CareerProfile:
    """Create a new profile version and make it current."""
    existing = await db.execute(
        select(CareerProfile).where(CareerProfile.user_id == user_id, CareerProfile.is_current.is_(True))
    )
    for old in existing.scalars():
        old.is_current = False

    payload = data.model_dump(exclude={"education", "experiences", "projects", "certifications"})
    profile = CareerProfile(
        user_id=user_id,
        version=await _next_version(db, user_id) if versioned else 1,
        is_current=True,
        **payload,
    )
    db.add(profile)
    _build_children(profile, data)
    await db.commit()
    await db.refresh(profile)
    return profile


async def restore_version(db: AsyncSession, user_id: str, version_id: str) -> CareerProfile:
    source = await db.get(CareerProfile, version_id)
    if source is None or source.user_id != user_id:
        raise NotFoundError("Profile version not found")
    data = CareerProfileCreate(
        **{k: getattr(source, k) for k in (
            "full_name", "email", "phone", "location", "linkedin", "github", "portfolio_url",
            "social_links", "headline", "summary", "career_objective", "technical_skills", "soft_skills",
            "achievements", "workshops_presentations", "extracurricular", "target_roles", "experience_level")},
        education=[_education_payload(e) for e in source.education],
        experiences=[_experience_payload(x) for x in source.experiences],
        projects=[_project_payload(p) for p in source.projects],
        certifications=[_certification_payload(c) for c in source.certifications],
    )
    return await save_profile(db, user_id, data)


def profile_to_create_payload(profile) -> "CareerProfileCreate":
    """Snapshot a stored profile as a create payload (used for new versions)."""
    from app.schemas.profile import (
        CareerProfileCreate, CertificationBase, EducationBase, ExperienceBase, ProjectBase,
    )

    return CareerProfileCreate(
        **{k: getattr(profile, k) for k in (
            "full_name", "email", "phone", "location", "linkedin", "github", "portfolio_url",
            "social_links", "headline", "summary", "career_objective", "technical_skills", "soft_skills",
            "achievements", "workshops_presentations", "extracurricular", "target_roles", "experience_level")},
        education=[EducationBase(**_education_payload(e)) for e in profile.education],
        experiences=[ExperienceBase(**_experience_payload(x)) for x in profile.experiences],
        projects=[ProjectBase(**_project_payload(p)) for p in profile.projects],
        certifications=[CertificationBase(**_certification_payload(c)) for c in profile.certifications],
    )


async def delete_profiles(db: AsyncSession, user_id: str) -> None:
    result = await db.execute(select(CareerProfile).where(CareerProfile.user_id == user_id))
    for row in result.scalars():
        await db.delete(row)
    await db.commit()


def _education_payload(row: Education) -> dict:
    return {k: getattr(row, k) for k in (
        "institution", "degree", "field_of_study", "start_date", "end_date", "grade", "location", "details")}


def _experience_payload(row: Experience) -> dict:
    return {k: getattr(row, k) for k in (
        "kind", "company", "title", "location", "start_date", "end_date", "is_current",
        "description", "highlights", "technologies")}


def _project_payload(row: Project) -> dict:
    return {k: getattr(row, k) for k in (
        "name", "role", "description", "highlights", "technologies", "link", "start_date", "end_date")}


def _certification_payload(row: Certification) -> dict:
    return {k: getattr(row, k) for k in ("name", "issuer", "issue_date", "credential_id", "link")}
