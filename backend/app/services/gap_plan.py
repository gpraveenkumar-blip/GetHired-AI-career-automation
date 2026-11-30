"""Turn a resume/job match into an approval-gated fix plan.

Nothing here writes to the profile. The plan is a proposal; only an explicit
approval in `apply_plan` changes data, and only for skills the user ticked.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationError
from app.generation.matching import match_profile_to_job, rank_projects
from app.models.documents import JobDescription
from app.schemas.gap import GapPlan, GapPlanApplyRequest, GapSkill
from app.services import profile_service

_EVIDENCE_FIELDS = ("headline", "summary")


def _norm(value: str) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum() or ch in "+#.")


def _evidence_for(skill: str, profile) -> Optional[str]:
    """Return a short description of where the profile already proves this skill."""
    needle = _norm(skill)
    if not needle:
        return None

    for field in _EVIDENCE_FIELDS:
        if needle in _norm(getattr(profile, field, "") or ""):
            return f"mentioned in your {field}"

    for project in profile.projects or []:
        haystack = _norm(" ".join([project.name or "", project.description or "",
                                   " ".join(project.technologies or []),
                                   " ".join(project.highlights or [])]))
        if needle in haystack:
            return f"used in project '{project.name}'"

    for role in profile.experiences or []:
        haystack = _norm(" ".join([role.title or "", role.company or "", role.description or "",
                                   " ".join(role.highlights or []),
                                   " ".join(role.technologies or [])]))
        if needle in haystack:
            return f"used in role '{role.title}'"

    for cert in profile.certifications or []:
        if needle in _norm(cert.name or ""):
            return f"covered by certification '{cert.name}'"

    return None


def build_plan(profile, analysis: Dict[str, Any], match, *,
               job_description_id: Optional[str] = None,
               job_title: Optional[str] = None,
               company: Optional[str] = None) -> GapPlan:
    existing = {_norm(s) for s in (profile.technical_skills or [])}
    existing |= {_norm(s) for s in (profile.soft_skills or [])}

    skills: List[GapSkill] = []
    seen = set()
    for source, values in (("required", analysis.get("required_skills") or []),
                           ("preferred", analysis.get("preferred_skills") or [])):
        for raw in values:
            label = str(raw).strip()
            key = _norm(label)
            if not key or key in seen:
                continue
            seen.add(key)
            evidence = _evidence_for(label, profile)
            skills.append(GapSkill(
                skill=label,
                source=source,
                already_in_profile=key in existing,
                evidence=evidence,
                safe_to_claim=bool(evidence) or key in existing,
            ))

    missing = [s for s in skills if not s.already_in_profile]
    ranked = rank_projects(profile, analysis.get("keywords") or analysis.get("required_skills"), limit=4)

    recommendations = list(match.recommendations)
    if missing:
        safe = [s.skill for s in missing if s.safe_to_claim]
        unsafe = [s.skill for s in missing if not s.safe_to_claim]
        if safe:
            recommendations.append(
                "Approve these and they will be added to your profile: " + ", ".join(safe[:6]) + ".")
        if unsafe:
            recommendations.append(
                "No evidence for these anywhere in your profile — add them yourself only if true: "
                + ", ".join(unsafe[:6]) + ".")

    return GapPlan(
        job_description_id=job_description_id,
        job_title=job_title,
        company=company,
        match_score=match.match_score,
        skills=skills,
        prioritised_projects=[p["name"] for p in ranked if p["relevance"] > 0][:3],
        recommendations=recommendations,
        explanation=match.explanation,
    )


async def _resolve_job(db: AsyncSession, user_id: str, request: GapPlanApplyRequest
                       ) -> Tuple[Dict[str, Any], Optional[str], Optional[str], Optional[str], str]:
    from app.document_processing.job_parser import JobAnalyzer
    from app.llm.router import ModelRouter

    description = request.description or ""
    job_id = request.job_description_id
    title, company = request.job_title, request.company

    if job_id:
        row = await db.get(JobDescription, job_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Job description not found")
        description = description or row.raw_text
        title = title or row.title
        company = company or row.company

    if len(description.strip()) < 30:
        raise ValidationError("Provide a job description or a saved job_description_id")

    analyzer = JobAnalyzer(ModelRouter(db))
    analysis, _ = await analyzer.analyze(user_id, title, company, description)
    return analysis.model_dump(), job_id, title, company, description


async def plan_for_job(db: AsyncSession, user_id: str, *,
                       job_description_id: Optional[str] = None,
                       description: Optional[str] = None,
                       job_title: Optional[str] = None,
                       company: Optional[str] = None) -> GapPlan:
    profile = await profile_service.require_current_profile(db, user_id)
    analysis, job_id, title, company, _ = await _resolve_job(
        db, user_id,
        GapPlanApplyRequest(job_description_id=job_description_id, description=description,
                            job_title=job_title, company=company),
    )
    match = match_profile_to_job(profile, analysis)
    return build_plan(profile, analysis, match, job_description_id=job_id,
                      job_title=title, company=company)


async def apply_plan(db: AsyncSession, user_id: str, request: GapPlanApplyRequest) -> Dict[str, Any]:
    profile = await profile_service.require_current_profile(db, user_id)
    analysis, job_id, title, company, description = await _resolve_job(db, user_id, request)
    match = match_profile_to_job(profile, analysis)

    offered = {_norm(s.skill): s.skill for s in
               build_plan(profile, analysis, match, job_description_id=job_id).skills}
    existing = {_norm(s) for s in (profile.technical_skills or [])}

    added, skipped = [], []
    for raw in request.approved_skills:
        key = _norm(raw)
        canonical = offered.get(key, str(raw).strip())
        if not key or key in existing:
            continue
        if key not in offered:
            # Not part of this job's requirements: refuse rather than let an
            # arbitrary string into the profile.
            skipped.append(canonical)
            continue
        added.append(canonical)
        existing.add(key)

    if added:
        payload = profile_service.profile_to_create_payload(profile)
        payload.technical_skills = list(profile.technical_skills or []) + added
        profile = await profile_service.save_profile(db, user_id, payload)

    resume = None
    if request.regenerate_resume:
        from app.generation.resume_pipeline import ResumeGenerationService
        from app.schemas.generation import ResumeGenerateRequest

        service = ResumeGenerationService(db)
        row = await service.generate(user_id, profile, ResumeGenerateRequest(
            job_title=title, company=company, job_description=description,
            job_description_id=job_id, role_type=request.role_type, template=request.template,
        ))
        from app.schemas.generation import ResumeRead

        resume = ResumeRead.model_validate(row)

    return {
        "profile_version": profile.version,
        "added_skills": added,
        "skipped_skills": skipped,
        "resume": resume,
    }
