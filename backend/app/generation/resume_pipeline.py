"""Resume generation pipeline.

profile -> job analysis -> ranking -> prompt -> provider -> validation ->
fact guard -> PDF/DOCX rendering -> saved version.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import NotFoundError, ValidationError
from app.document_processing.job_parser import JobAnalyzer
from app.generation.context import build_job_analysis_context, profile_json, projects_json
from app.generation.fact_guard import verify_resume_content
from app.generation.matching import rank_projects, rank_skills
from app.generation.renderers.resume_docx import render_resume_docx
from app.generation.renderers.resume_pdf import render_resume_pdf
from app.generation.renderers.templates import DEFAULT_TEMPLATE_KEY, TEMPLATES, get_template
from app.llm.interfaces import LLMRequest, Message
from app.llm.router import ModelRouter
from app.generation.validated_generation import generate_content
from app.models.documents import JobDescription
from app.models.generation import GeneratedResume
from app.prompts.resume.prompts import get_resume_prompt
from app.schemas.generation import ResumeContent, ResumeGenerateRequest
from app.services.history import record_generation

logger = logging.getLogger("gethired.resume")


def _resume_completeness(content) -> str | None:
    data = content.model_dump()
    roles = [r for r in data.get("experience") or []
             if (r.get("title") or r.get("company")) and r.get("bullets")]
    projects = [p for p in data.get("projects") or [] if p.get("name") and p.get("bullets")]
    if not roles and not projects:
        return ("The resume you returned is empty or a blank skeleton. Fill every field from the "
                "candidate profile: at least one role with title, company and bullets, and one project "
                "with a name and bullets.")
    # An empty summary is fine: it is backfilled from the profile after validation.
    return None


class ResumeGenerationService:
    def __init__(self, session: AsyncSession, transport=None) -> None:
        self.session = session
        self.router = ModelRouter(session)
        self.transport = transport

    async def _job_text(self, user_id: str, request: ResumeGenerateRequest) -> tuple[str, Optional[str]]:
        if request.job_description:
            return request.job_description, None
        if request.job_description_id:
            row = await self.session.get(JobDescription, request.job_description_id)
            if row is None or row.user_id != user_id:
                raise NotFoundError("Job description not found")
            return row.raw_text, row.id
        if request.job_title:
            return (
                f"{request.job_title}" + (f" at {request.company}" if request.company else ""),
                None,
            )
        return "", None

    async def generate(self, user_id: str, profile, request: ResumeGenerateRequest) -> GeneratedResume:
        started = time.perf_counter()
        job_text, job_id = await self._job_text(user_id, request)
        analyzer = JobAnalyzer(self.router)
        analysis, _meta = await analyzer.analyze(
            user_id, request.job_title, request.company, job_text or "General professional resume",
            use_llm=bool(job_text) and len(job_text) > 60,
        )
        analysis_dict = analysis.model_dump()

        if request.template and request.template not in TEMPLATES:
            raise ValidationError(
                f"Unknown resume template '{request.template}'",
                details={"supported": sorted(TEMPLATES)},
            )
        settings_row = await self.router.manager.get_settings(user_id)
        template = get_template(
            request.template
            or (settings_row.preferences or {}).get("resume_template")
            or DEFAULT_TEMPLATE_KEY
        )

        ranked = rank_projects(profile, analysis.keywords or analysis.required_skills, limit=4)
        skills = rank_skills(profile, analysis.keywords or analysis.required_skills)[:24]

        prompt = get_resume_prompt(request.role_type)
        user_prompt = prompt.render(
            job_title=request.job_title or "Not specified",
            company=request.company or "Not specified",
            job_analysis=build_job_analysis_context(analysis_dict),
            profile=profile_json(profile),
            projects=projects_json(ranked),
            skills=", ".join(skills),
            tone=request.tone,
            max_bullets=request.max_bullets_per_role,
        )

        content, result = await generate_content(
            self.router, user_id=user_id, task="resume",
            system=prompt.system, prompt=user_prompt, schema=prompt.output_schema,
            model_cls=ResumeContent, temperature=0.3, max_tokens=4000,
            transport=self.transport, provider_id=request.provider_id,
            model_override=request.model, semantic_check=_resume_completeness,
        )
        payload, issues = verify_resume_content(content.model_dump(), profile)
        # A free model may leave these blank; fall back to the candidate's own words.
        if not payload.get("headline"):
            payload["headline"] = profile.headline or (
                (profile.target_roles or [""])[0] if profile.target_roles else "")
        if not payload.get("summary"):
            payload["summary"] = (profile.summary or "")[:600]
        if not payload.get("experience") and not payload.get("projects"):
            raise ValidationError(
                "The generated resume had no verifiable content.",
                details={
                    "removed_items": issues[:5],
                    "hint": "Either your profile has no roles/projects, or the model produced content the "
                            "fact guard could not verify. Try a stronger model for the resume task.",
                },
            )
        if issues:
            logger.info("fact guard removed %s unsupported items", len(issues))

        version = (await self.session.execute(
            select(func.count(GeneratedResume.id)).where(GeneratedResume.user_id == user_id)
        )).scalar_one() + 1

        row = GeneratedResume(
            user_id=user_id,
            profile_id=profile.id,
            job_description_id=job_id,
            title=self._title(request, profile),
            role_type=request.role_type,
            provider_key=result.provider_key,
            model_id=result.model,
            prompt_version=prompt.version,
            content=payload,
            version=version,
            status="completed",
        )
        self.session.add(row)
        await self.session.flush()

        base = settings.storage_path / "generated" / user_id
        pdf_path = base / f"resume_{row.id}.pdf"
        docx_path = base / f"resume_{row.id}.docx"
        render_resume_pdf(profile, payload, pdf_path, template)
        render_resume_docx(profile, payload, docx_path, template)
        row.pdf_path = str(pdf_path)
        row.docx_path = str(docx_path)
        row.content = {
            **payload,
            "template": template.key,
            "validation": {"removed_items": issues, "provider": result.provider_key,
                           "model": result.model, "fallback_used": result.fallback_used,
                           "routed_via": result.routed_via},
        }
        await self.session.commit()
        await self.session.refresh(row)

        await record_generation(
            self.session, user_id=user_id, asset_type="resume", asset_id=row.id, task="resume",
            provider_key=result.provider_key, model_id=result.model, prompt_version=prompt.version,
            latency_ms=int((time.perf_counter() - started) * 1000),
            prompt_tokens=result.response.usage.prompt_tokens,
            completion_tokens=result.response.usage.completion_tokens,
        )
        return row

    @staticmethod
    def _title(request: ResumeGenerateRequest, profile) -> str:
        if request.job_title:
            return f"{request.job_title}" + (f" — {request.company}" if request.company else "")
        role = request.role_type.replace("_", " ").title()
        return f"{role} Resume" + (f" — {profile.full_name}" if profile.full_name else "")
