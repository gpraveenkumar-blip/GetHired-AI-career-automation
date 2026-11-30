"""Requirement-by-requirement comparison: job posting vs profile vs resume.

The point of this table is to separate two very different situations:

  * the candidate has the skill but the resume omits it  -> fix the resume
  * the candidate has no evidence anywhere              -> do not claim it

Everything is deterministic; no model assigns a status.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationError
from app.generation.matching import _contains, match_profile_to_job
from app.models.generation import GeneratedResume
from app.services import ats_service, profile_service
from app.services.gap_plan import _evidence_for

STATUS_MATCHED = "matched"
STATUS_PROFILE_ONLY = "in_profile_not_resume"
STATUS_RESUME_ONLY = "in_resume_not_profile"
STATUS_MISSING = "missing"

STATUS_LABEL = {
    STATUS_MATCHED: "Matched",
    STATUS_PROFILE_ONLY: "In your profile, missing from this resume",
    STATUS_RESUME_ONLY: "In the resume, not evidenced in your profile",
    STATUS_MISSING: "No evidence anywhere",
}


def _resume_evidence(text: str, term: str) -> Optional[str]:
    if not text or not term:
        return None
    for line in text.splitlines():
        if _contains(line, term):
            cleaned = line.strip(" •-\t")
            return cleaned[:120]
    return None


def _row(requirement: str, category: str, profile_evidence: Optional[str],
         resume_evidence: Optional[str]) -> Dict[str, Any]:
    if profile_evidence and resume_evidence:
        status = STATUS_MATCHED
    elif profile_evidence:
        status = STATUS_PROFILE_ONLY
    elif resume_evidence:
        status = STATUS_RESUME_ONLY
    else:
        status = STATUS_MISSING

    if status == STATUS_MATCHED:
        recommendation = "Nothing to do; it appears in both."
    elif status == STATUS_PROFILE_ONLY:
        recommendation = "Add this to the resume — your profile already proves it."
    elif status == STATUS_RESUME_ONLY:
        recommendation = ("Add it to your Career Profile so the resume can prove it, "
                          "or remove it from the resume.")
    else:
        recommendation = ("No evidence in your profile. Only add it after you can show it in a "
                          "project, role or certification.")

    return {
        "requirement": requirement,
        "category": category,
        "status": status,
        "status_label": STATUS_LABEL[status],
        "profile_evidence": profile_evidence,
        "resume_evidence": resume_evidence,
        "recommendation": recommendation,
    }


async def _resume_text(db: AsyncSession, user_id: str, *, resume_id: Optional[str],
                       document_id: Optional[str]) -> Tuple[str, Optional[str]]:
    if resume_id or document_id:
        text, _ = await ats_service.load_resume(db, user_id, resume_id=resume_id,
                                                document_id=document_id, text=None)
        return text, resume_id
    result = await db.execute(
        select(GeneratedResume).where(GeneratedResume.user_id == user_id)
        .order_by(GeneratedResume.created_at.desc())
    )
    latest = result.scalars().first()
    if latest is None:
        return "", None
    profile = await profile_service.require_current_profile(db, user_id)
    return ats_service.content_to_text(latest.content or {}, profile), latest.id


async def compare(db: AsyncSession, user_id: str, *, job_description_id: Optional[str] = None,
                  description: Optional[str] = None, resume_id: Optional[str] = None,
                  document_id: Optional[str] = None) -> Dict[str, Any]:
    profile = await profile_service.require_current_profile(db, user_id)
    analysis = await ats_service.resolve_analysis(
        db, user_id, job_description_id=job_description_id, description=description)
    text, used_resume_id = await _resume_text(db, user_id, resume_id=resume_id,
                                              document_id=document_id)

    rows: List[Dict[str, Any]] = []
    seen = set()

    def add(requirement: str, category: str) -> None:
        key = (requirement or "").strip().lower()
        if not key or key in seen:
            return
        seen.add(key)
        rows.append(_row(requirement, category,
                         _evidence_for(requirement, profile),
                         _resume_evidence(text, requirement)))

    for skill in analysis.get("required_skills") or []:
        add(skill, "mandatory")
    for skill in analysis.get("preferred_skills") or []:
        add(skill, "preferred")
    for keyword in (analysis.get("keywords") or [])[:15]:
        add(keyword, "keyword")

    experience_requirement = (analysis.get("experience_requirements") or "").strip()
    if experience_requirement:
        resume_evidence = None
        match = re.search(r"\d+", experience_requirement)
        if match and text and re.search(rf"{match.group(0)}\+?\s*years?", text, re.I):
            resume_evidence = f"resume states {match.group(0)}+ years"
        rows.append(_row(experience_requirement, "experience",
                         "profile states experience" if profile.experiences else None,
                         resume_evidence))

    education_requirement = (analysis.get("education_requirements") or "").strip()
    if education_requirement:
        rows.append(_row(education_requirement, "education",
                         "profile lists education" if profile.education else None,
                         "education section present" if "education" in text.lower() else None))

    order = {STATUS_MISSING: 0, STATUS_PROFILE_ONLY: 1, STATUS_RESUME_ONLY: 2, STATUS_MATCHED: 3}
    rows.sort(key=lambda r: (order[r["status"]], r["category"] != "mandatory"))

    counts = {status: sum(1 for r in rows if r["status"] == status) for status in order}
    match = match_profile_to_job(profile, analysis)

    return {
        "resume_id": used_resume_id,
        "job_title": analysis.get("role_summary", "")[:120] or None,
        "rows": rows,
        "summary": {
            "total": len(rows),
            "matched": counts[STATUS_MATCHED],
            "in_profile_not_resume": counts[STATUS_PROFILE_ONLY],
            "in_resume_not_profile": counts[STATUS_RESUME_ONLY],
            "missing": counts[STATUS_MISSING],
        },
        "top_gaps": [r["requirement"] for r in rows if r["status"] == STATUS_MISSING][:6],
        "quick_wins": [r["requirement"] for r in rows if r["status"] == STATUS_PROFILE_ONLY][:6],
        "match_score": match.match_score,
        "disclaimer": ("Statuses come from comparing your profile and this resume with the posting's "
                       "own wording. 'No evidence' means GetHired found nothing — not that you "
                       "lack the skill."),
    }
