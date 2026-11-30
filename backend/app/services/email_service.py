"""Generate job-application emails from the supplied templates."""
from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.llm.interfaces import LLMRequest, Message
from app.llm.router import ModelRouter
from app.models.documents import JobDescription
from app.prompts.email.templates import (
    EmailTemplate,
    fill,
    get_template,
    unresolved,
)
from app.schemas.email import EmailGenerateRequest
from app.services import profile_service
from app.services.history import record_generation

logger = logging.getLogger("gethired.email")

SYSTEM = """You fill a job-application email template with real information.

RULES
1. Keep the template's structure, paragraph order and professional tone.
2. Replace every [bracketed instruction] with a concrete, specific phrase.
3. Use only facts from the candidate profile and the job description supplied. Never invent
   an employer, a metric, a project, a degree or a company detail you were not given.
4. If a detail is unknown, write a neutral, truthful phrase instead of inventing one
   (for example "your team's work" rather than a specific product name).
5. No placeholders may remain in the output. No markdown.
6. Return JSON only: {"subject": "...", "body": "..."}."""


def _profile_brief(profile) -> Dict[str, Any]:
    def degree_rank(item) -> int:
        degree = " ".join(x for x in (item.degree, item.field_of_study) if x).lower()
        levels = (
            (7, ("phd", "ph.d", "doctorate")),
            (6, ("m.tech", "mtech", "master", "mba", "m.sc", "msc", "mca")),
            (5, ("b.tech", "btech", "bachelor", "b.sc", "bsc", "bca", "bba")),
            (4, ("diploma", "polytechnic")),
        )
        return next((rank for rank, words in levels if any(word in degree for word in words)), 1)

    education = sorted(profile.education or [], key=degree_rank, reverse=True)
    top_education = education[0] if education else None
    return {
        "name": profile.full_name,
        "headline": profile.headline,
        "summary": (profile.summary or "")[:600],
        "degree": " ".join(x for x in (getattr(top_education, "degree", None),
                                         getattr(top_education, "field_of_study", None)) if x) or None,
        "institution": top_education.institution if top_education else None,
        "graduation": top_education.end_date if top_education else None,
        "skills": list(profile.technical_skills or [])[:12],
        "soft_skills": list(profile.soft_skills or [])[:8],
        "experience_level": profile.experience_level,
        "projects": [p.name for p in (profile.projects or [])][:3],
        "companies": [e.company for e in (profile.experiences or [])][:3],
        "target_roles": list(profile.target_roles or [])[:5],
    }


def _deterministic_fill(template: EmailTemplate, request: EmailGenerateRequest, profile) -> tuple[str, str]:
    brief = _profile_brief(profile)
    degree = " ".join(x for x in (brief["degree"], brief["institution"]) if x) or "relevant academic background"
    skills = ", ".join(brief["skills"][:5]) or "the knowledge gained through my coursework and projects"
    role_field = profile.headline or (brief["target_roles"][0] if brief["target_roles"] else request.job_title)

    body_template = template.body
    years_placeholder = "[mention number of years, e.g., five years]"
    if template.key == "experienced":
        years_value = (request.years_experience or "").strip()
        if years_value:
            # Keep the PDF's original wording as the source template, but render a
            # grammatically correct sentence when the candidate supplies a duration.
            if years_value.isdigit():
                years_value = f"{years_value} years"
            body_template = body_template.replace(
                f"With a {years_placeholder} of experience in",
                f"With {years_value} of experience in",
            )
        else:
            # Do not guess years of experience when the candidate has not supplied it.
            body_template = body_template.replace(
                f"With a {years_placeholder} of experience in", "With relevant experience in"
            )

    values = {
        "[Position Title]": request.job_title,
        "[Company Name]": request.company,
        "[where you found the job posting, e.g., LinkedIn]": request.source or "the job posting",
        "[Hiring Manager's Name]": request.hiring_manager or "Hiring Manager",
        "[mention your degree and field of study, e.g., Bachelor's degree in Computer Science]": degree,
        "[mention relevant skills or knowledge areas, e.g., programming languages, data analysis, or problem-solving]": skills,
        "[mention relevant skills or experiences, e.g., project management, client relations, and data analysis]": skills,
        "[mention relevant skills or experiences]": skills,
        "[mention relevant field or industry, e.g., technology or marketing]": role_field or "the relevant field",
        "[relevant field or industry]": role_field or "the relevant field",
        "[mention something specific about the company, such as its recent achievements, values, or projects]":
            "the opportunity to apply my skills and contribute to this role",
        "[mention something that aligns with your values or interests, such as its commitment to sustainability or its focus on cutting-edge technology]":
            "building a team to deliver meaningful work",
        "[mention something specific about the company, such as its innovative projects, company culture, or commitment to employee growth and development]":
            "the opportunity to apply my academic learning and project experience",
        "[mention something that aligns with your values or interests, such as sustainability or social responsibility]":
            "providing opportunities to learn and contribute",
        "[mention specific aspects of the company that excite you, such as its innovative projects, company culture, or mission statement]":
            "opportunity to contribute to the team",
        "_fallback_title": request.job_title,
    }

    filled_template = EmailTemplate(
        key=template.key, label=template.label, audience=template.audience,
        subject=template.subject, body=body_template,
    )
    subject, body = fill(filled_template, values)
    # A final neutral cleanup for the experienced template when duration was not supplied.
    body = body.replace("With relevant of experience in", "With relevant experience in")
    return subject, body


async def generate_email(db: AsyncSession, user_id: str, request: EmailGenerateRequest) -> Dict[str, Any]:
    profile = await profile_service.require_current_profile(db, user_id)
    template = get_template(request.template)

    description = request.job_description or ""
    if request.job_description_id:
        row = await db.get(JobDescription, request.job_description_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Job description not found")
        description = description or row.raw_text

    subject, body = _deterministic_fill(template, request, profile)
    provider_key = model_id = None
    remaining: List[str] = []

    router = ModelRouter(db)
    prompt = (
        f"TEMPLATE ({template.label}):\n{template.body}\n\n"
        f"SUBJECT TEMPLATE:\n{template.subject}\n\n"
        f"ROLE: {request.job_title}\nCOMPANY: {request.company}\n"
        f"WHERE FOUND: {request.source or 'LinkedIn'}\n"
        f"HIRING MANAGER: {request.hiring_manager or 'unknown'}\n"
        f"TONE: {request.tone}\n"
        f"YEARS OF EXPERIENCE: {request.years_experience or 'not stated'}\n\n"
        f"CANDIDATE PROFILE:\n{json.dumps(_profile_brief(profile), ensure_ascii=False)}\n\n"
        f"JOB DESCRIPTION (may be empty):\n{description[:6000]}"
    )
    try:
        result = await router.run(
            user_id, "cover_letter",
            lambda model: LLMRequest(messages=[Message(role="user", content=prompt)],
                                     model=model, temperature=0.4, max_tokens=1400)
            .with_system(SYSTEM),
            schema={"type": "object", "required": ["subject", "body"],
                    "properties": {"subject": {"type": "string"}, "body": {"type": "string"}}},
            provider_id=request.provider_id,
            model_override=request.model,
        )
        data = result.response.structured or {}
        if data.get("subject") and data.get("body"):
            subject, body = str(data["subject"]).strip(), str(data["body"]).strip()
            provider_key, model_id = result.provider_key, result.model
    except Exception as exc:  # fall back to the deterministic fill, never fail the request
        logger.info("email generation fell back to template fill: %s", exc.__class__.__name__)

    remaining = unresolved(subject) + unresolved(body)
    await record_generation(
        db, user_id=user_id, asset_type="email", asset_id=None, task="email",
        provider_key=provider_key, model_id=model_id, status="success" if not remaining else "partial",
    )
    return {"template": template.key, "subject": subject, "body": body,
            "provider_key": provider_key, "model_id": model_id,
            "unfilled_placeholders": remaining}
