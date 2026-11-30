"""Build a resume rewrite proposal, then apply only what the user approved."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.generation.resume_pipeline import ResumeGenerationService
from app.llm.interfaces import LLMResponse
from app.llm.router import RouteResult
from app.models.generation import GeneratedResume, TailoringProposal
from app.schemas.generation import ResumeGenerateRequest, ResumeRead
from app.schemas.tailoring import (
    TailorApproveRequest,
    TailorPlanRequest,
    TailorProposalRead,
    TailorSection,
)
from app.services import profile_service


def _profile_summary(profile) -> str:
    return (profile.summary or "").strip()


def _profile_objective(profile) -> str:
    return (getattr(profile, "career_objective", None) or "").strip()


def _profile_skills(profile) -> List[str]:
    return list(profile.technical_skills or [])


def _profile_soft_skills(profile) -> List[str]:
    return list(profile.soft_skills or [])


def _profile_experience(profile) -> List[Dict[str, Any]]:
    return [{"company": x.company or "", "title": x.title or "",
             "bullets": list(x.highlights or [])} for x in (profile.experiences or [])]


def _profile_projects(profile) -> List[Dict[str, Any]]:
    return [{"name": p.name or "", "role": getattr(p, "role", None),
             "description": p.description or "", "bullets": list(p.highlights or [])}
            for p in (profile.projects or [])]


def _match_exp_index(role: Dict[str, Any], originals: List[Dict[str, Any]]) -> Optional[int]:
    company = (role.get("company") or "").strip().casefold()
    title = (role.get("title") or "").strip().casefold()
    for index, item in enumerate(originals):
        if item["company"].strip().casefold() == company and item["title"].strip().casefold() == title:
            return index
    return None


def build_sections(profile, payload: Dict[str, Any]) -> List[TailorSection]:
    sections: List[TailorSection] = []

    original_summary = _profile_summary(profile)
    proposed_summary = (payload.get("summary") or "").strip()
    sections.append(TailorSection(
        id="summary", label="Professional summary", original=original_summary,
        proposed=proposed_summary, changed=bool(proposed_summary) and proposed_summary != original_summary,
    ))

    original_objective = _profile_objective(profile)
    proposed_objective = (payload.get("objective") or "").strip()
    sections.append(TailorSection(
        id="objective", label="Career objective", original=original_objective,
        proposed=proposed_objective, changed=bool(proposed_objective) and proposed_objective != original_objective,
    ))

    original_skills = _profile_skills(profile)
    proposed_skills = list(payload.get("technical_skills") or payload.get("skills") or [])
    sections.append(TailorSection(
        id="skills", label="Technical skills", original=original_skills,
        proposed=proposed_skills, changed=proposed_skills != original_skills,
        detail={"added": [s for s in proposed_skills if s.casefold() not in {x.casefold() for x in original_skills}],
                "removed": [s for s in original_skills if s.casefold() not in {x.casefold() for x in proposed_skills}]},
    ))

    original_soft = _profile_soft_skills(profile)
    proposed_soft = list(payload.get("soft_skills") or [])
    sections.append(TailorSection(
        id="soft_skills", label="Soft skills", original=original_soft,
        proposed=proposed_soft, changed=proposed_soft != original_soft,
    ))

    original_exp = _profile_experience(profile)
    for index, role in enumerate(payload.get("experience") or []):
        match_index = _match_exp_index(role, original_exp)
        original = original_exp[match_index]["bullets"] if match_index is not None else []
        bullets = list(role.get("bullets") or [])
        sections.append(TailorSection(
            id=f"experience-{index}",
            label=f"{role.get('title') or 'Role'} — {role.get('company') or ''}".strip(" —"),
            original=original, proposed=bullets, changed=bullets != original,
            detail={"profile_index": match_index},
        ))

    original_projects = _profile_projects(profile)
    for index, project in enumerate(payload.get("projects") or []):
        name = (project.get("name") or "").strip().casefold()
        match_index = next((i for i, item in enumerate(original_projects)
                            if item["name"].strip().casefold() == name), None)
        original = original_projects[match_index]["bullets"] if match_index is not None else []
        bullets = list(project.get("bullets") or [])
        sections.append(TailorSection(
            id=f"project-{index}", label=project.get("name") or f"Project {index + 1}",
            original=original, proposed=bullets, changed=bullets != original,
            detail={"profile_index": match_index},
        ))
    return sections


async def plan(db: AsyncSession, user_id: str, request: TailorPlanRequest) -> TailorProposalRead:
    profile = await profile_service.require_current_profile(db, user_id)
    generator = ResumeGenerationService(db)

    produced = await generator.produce(user_id, profile, ResumeGenerateRequest(
        job_title=request.job_title, company=request.company,
        job_description=request.job_description, job_description_id=request.job_description_id,
        role_type=request.role_type, template=request.template,
        provider_id=request.provider_id, model=request.model,
    ))

    sections = build_sections(profile, produced["payload"])
    row = TailoringProposal(
        user_id=user_id,
        job_description_id=produced["job_id"],
        status="pending",
        title=generator._title(ResumeGenerateRequest(
            job_title=request.job_title, company=request.company, role_type=request.role_type), profile),
        payload={
            "sections": [s.model_dump() for s in sections],
            "content": produced["payload"],
            "template": produced["template"].key,
            "source_profile_id": profile.id,
            "request": {
                "job_title": request.job_title,
                "company": request.company,
                "role_type": request.role_type,
                "template": request.template,
            },
            "removed_items": produced["issues"],
            "elapsed_ms": produced["elapsed_ms"],
        },
        provider_key=produced["result"].provider_key,
        model_id=produced["result"].model,
        prompt_version=produced["prompt_version"],
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return to_read(row)


def to_read(row: TailoringProposal) -> TailorProposalRead:
    payload = row.payload or {}
    return TailorProposalRead(
        id=row.id, status=row.status, title=row.title,
        job_description_id=row.job_description_id,
        sections=[TailorSection(**item) for item in payload.get("sections", [])],
        removed_items=payload.get("removed_items", []),
    )


async def get(db: AsyncSession, user_id: str, proposal_id: str) -> TailoringProposal:
    row = await db.get(TailoringProposal, proposal_id)
    if row is None or row.user_id != user_id:
        raise NotFoundError("Tailoring proposal not found")
    return row


async def reject(db: AsyncSession, user_id: str, proposal_id: str) -> TailorProposalRead:
    row = await get(db, user_id, proposal_id)
    if row.status != "pending":
        raise ConflictError(f"This proposal is already {row.status}")
    row.status = "rejected"
    await db.commit()
    await db.refresh(row)
    return to_read(row)


def _apply_decisions(profile, payload: Dict[str, Any],
                     decisions: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Apply only explicitly approved proposals; all other wording stays factual/original."""
    content = dict(payload.get("content") or {})
    sections = {s["id"]: s for s in payload.get("sections", [])}

    def decision(section_id: str) -> Optional[Dict[str, Any]]:
        return decisions.get(section_id)

    def edited_lines(choice: Dict[str, Any], proposed: Any) -> List[str]:
        raw = choice.get("edited_text")
        if raw is not None:
            # The review UI uses one bullet per line. Do not split on commas:
            # commas are normal punctuation inside a resume bullet.
            return [line.strip(" •\t") for line in str(raw).splitlines() if line.strip(" •\t")]
        if isinstance(proposed, list):
            return list(proposed)
        return [str(proposed).strip()] if proposed else []

    summary = decision("summary")
    content["summary"] = ((summary.get("edited_text") or sections["summary"].get("proposed") or "").strip()
                          if summary and summary.get("approved") else _profile_summary(profile))

    objective = decision("objective")
    if objective and objective.get("approved"):
        approved_objective = (objective.get("edited_text") or sections["objective"].get("proposed") or "").strip()
        content["objective"] = approved_objective or (_profile_objective(profile) or None)
    else:
        content["objective"] = _profile_objective(profile) or None

    skills = decision("skills")
    if skills and skills.get("approved"):
        approved_skills = edited_lines(skills, sections["skills"].get("proposed"))
    else:
        approved_skills = _profile_skills(profile)
    content["technical_skills"] = approved_skills
    content["skills"] = approved_skills

    soft = decision("soft_skills")
    content["soft_skills"] = (edited_lines(soft, sections["soft_skills"].get("proposed"))
                              if soft and soft.get("approved") else _profile_soft_skills(profile))

    original_exp = _profile_experience(profile)
    for index, role in enumerate(content.get("experience") or []):
        section_id = f"experience-{index}"
        choice = decision(section_id)
        original_index = (sections.get(section_id, {}).get("detail") or {}).get("profile_index")
        if choice and choice.get("approved"):
            role["bullets"] = edited_lines(choice, sections.get(section_id, {}).get("proposed"))
        elif original_index is not None and original_index < len(original_exp):
            role["bullets"] = list(original_exp[original_index]["bullets"])
        else:
            role["bullets"] = []

    original_projects = _profile_projects(profile)
    for index, project in enumerate(content.get("projects") or []):
        section_id = f"project-{index}"
        choice = decision(section_id)
        original_index = (sections.get(section_id, {}).get("detail") or {}).get("profile_index")
        if choice and choice.get("approved"):
            project["bullets"] = edited_lines(choice, sections.get(section_id, {}).get("proposed"))
        elif original_index is not None and original_index < len(original_projects):
            project["bullets"] = list(original_projects[original_index]["bullets"])
        else:
            project["bullets"] = []

    content["experience"] = [r for r in (content.get("experience") or []) if r.get("bullets")]
    content["projects"] = [p for p in (content.get("projects") or []) if p.get("bullets")]
    return content


async def approve(db: AsyncSession, user_id: str, proposal_id: str,
                  request: TailorApproveRequest) -> Dict[str, Any]:
    row = await get(db, user_id, proposal_id)
    if row.status != "pending":
        raise ConflictError(f"This proposal is already {row.status}")

    profile = await profile_service.require_current_profile(db, user_id)
    payload = row.payload or {}
    source_profile_id = payload.get("source_profile_id")
    if source_profile_id and source_profile_id != profile.id:
        raise ConflictError("Your Career Profile changed after this proposal was created. Generate a fresh proposal before approving it.")

    valid_section_ids = {item.get("id") for item in payload.get("sections", [])}
    unknown_decisions = [item.id for item in request.decisions if item.id not in valid_section_ids]
    if unknown_decisions:
        raise ConflictError("The approval request contains unknown sections: " + ", ".join(unknown_decisions))

    decisions = {d.id: d.model_dump() for d in request.decisions}
    content = _apply_decisions(profile, payload, decisions)
    from app.generation.fact_guard import verify_resume_content
    content, approval_issues = verify_resume_content(content, profile)

    if not (content.get("experience") or content.get("projects") or content.get("education")
            or content.get("technical_skills") or content.get("soft_skills")
            or content.get("certifications") or content.get("achievements")
            or content.get("workshops_presentations") or content.get("extracurricular")
            or content.get("summary") or content.get("objective")):
        raise ConflictError(
            "Nothing would remain after your rejections. Approve at least one section.")

    approved_ids = [d.id for d in request.decisions if d.approved]
    kept_ids = [s["id"] for s in payload.get("sections", []) if s["id"] not in approved_ids]

    stub = RouteResult(
        response=LLMResponse(text="", provider=row.provider_key or "manual",
                             model=row.model_id or "manual"),
        provider_key=row.provider_key or "manual",
        model=row.model_id or "manual",
        provider_name=row.provider_key or "manual",
        fallback_used=False,
    )
    from app.generation.renderers.templates import get_template

    produced = {
        "payload": content,
        "issues": [*(payload.get("removed_items", []) or []), *approval_issues],
        "result": stub,
        "template": get_template(request.template or payload.get("template")),
        "prompt_version": row.prompt_version,
        "job_id": row.job_description_id,
        "elapsed_ms": int(payload.get("elapsed_ms") or 0),
    }
    generator = ResumeGenerationService(db)
    original_request = payload.get("request") or {}
    resume = await generator.persist(user_id, profile, ResumeGenerateRequest(
        job_title=original_request.get("job_title") or None,
        company=original_request.get("company") or None,
        job_description=None,
        job_description_id=row.job_description_id,
        role_type=original_request.get("role_type") or "custom",
        template=request.template or original_request.get("template") or payload.get("template"),
    ), produced)
    resume.status = "tailored"

    row.status = "approved"
    row.applied_resume_id = resume.id
    await db.commit()
    await db.refresh(resume)

    return {
        "proposal_id": row.id,
        "status": row.status,
        "approved_sections": approved_ids,
        "kept_sections": kept_ids,
        "resume": ResumeRead.model_validate(resume),
    }
