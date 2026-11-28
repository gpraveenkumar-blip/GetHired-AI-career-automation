"""Cover letter generation pipeline."""
from __future__ import annotations

import time
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import NotFoundError, ValidationError
from app.document_processing.job_parser import JobAnalyzer
from app.generation.context import profile_json
from app.generation.fact_guard import verify_cover_letter
from app.generation.renderers.cover_letter_renderer import (
    render_cover_letter_docx,
    render_cover_letter_pdf,
)
from app.llm.interfaces import LLMRequest, Message
from app.llm.router import ModelRouter
from app.generation.validated_generation import generate_content
from app.models.documents import JobDescription
from app.models.generation import GeneratedCoverLetter, GeneratedResume
from app.prompts.cover_letter.prompts import get_cover_letter_prompt
from app.schemas.generation import CoverLetterContent, CoverLetterGenerateRequest
from app.services.history import record_generation


class CoverLetterGenerationService:
    def __init__(self, session: AsyncSession, transport=None) -> None:
        self.session = session
        self.router = ModelRouter(session)
        self.transport = transport

    async def generate(self, user_id: str, profile, request: CoverLetterGenerateRequest) -> GeneratedCoverLetter:
        started = time.perf_counter()
        job_text = request.job_description or ""
        job_id = request.job_description_id
        if job_id:
            row = await self.session.get(JobDescription, job_id)
            if row is None or row.user_id != user_id:
                raise NotFoundError("Job description not found")
            job_text = job_text or row.raw_text
        if len(job_text.strip()) < 30:
            raise ValidationError("Provide the job description text so the letter can be tailored.")

        resume_content = {}
        if request.resume_id:
            resume = await self.session.get(GeneratedResume, request.resume_id)
            if resume is None or resume.user_id != user_id:
                raise NotFoundError("Resume not found")
            resume_content = resume.content

        analyzer = JobAnalyzer(self.router)
        analysis, _ = await analyzer.analyze(user_id, request.job_title, request.company, job_text)
        prompt = get_cover_letter_prompt()
        user_prompt = prompt.render(
            job_title=request.job_title, company=request.company, tone=request.tone,
            job_description=job_text[:12000] + "\n\nKEY REQUIREMENTS: " + ", ".join(analysis.required_skills),
            profile=profile_json(profile),
            resume=__import__("json").dumps(resume_content, ensure_ascii=False)[:6000] if resume_content else "Not generated yet.",
        )

        content, result = await generate_content(
            self.router, user_id=user_id, task="cover_letter",
            system=prompt.system, prompt=user_prompt, schema=prompt.output_schema,
            model_cls=CoverLetterContent, temperature=0.4, max_tokens=1600,
            transport=self.transport, provider_id=request.provider_id,
            model_override=request.model,
            semantic_check=lambda content: (
                None if len(content.paragraphs) >= 2
                else "The letter needs at least two body paragraphs."),
        )
        defaults = {}
        if not content.greeting:
            defaults["greeting"] = "Dear Hiring Manager,"
        if not content.closing:
            defaults["closing"] = "Sincerely,"
        if defaults:
            content = content.model_copy(update=defaults)
        if len(content.paragraphs) < 2:
            raise ValidationError("The generated letter was too short. Please try again.")
        issues = verify_cover_letter(content.model_dump(), profile, request.company, request.job_title)

        body = "\n\n".join([
            content.greeting,
            *content.paragraphs,
            content.closing,
            content.signature or profile.full_name or "",
        ]).strip()

        row = GeneratedCoverLetter(
            user_id=user_id, profile_id=profile.id, job_description_id=job_id,
            resume_id=request.resume_id, company=request.company, job_title=request.job_title,
            body=body,
            content={**content.model_dump(), "validation": {"warnings": issues,
                                                            "provider": result.provider_key,
                                                            "model": result.model}},
            provider_key=result.provider_key, model_id=result.model, prompt_version=prompt.version,
            status="completed",
        )
        self.session.add(row)
        await self.session.flush()

        base = settings.storage_path / "generated" / user_id
        pdf_path = base / f"cover_letter_{row.id}.pdf"
        docx_path = base / f"cover_letter_{row.id}.docx"
        render_cover_letter_pdf(profile, content.model_dump(), pdf_path)
        render_cover_letter_docx(profile, content.model_dump(), docx_path)
        row.pdf_path, row.docx_path = str(pdf_path), str(docx_path)
        await self.session.commit()
        await self.session.refresh(row)

        await record_generation(
            self.session, user_id=user_id, asset_type="cover_letter", asset_id=row.id,
            task="cover_letter", provider_key=result.provider_key, model_id=result.model,
            prompt_version=prompt.version, latency_ms=int((time.perf_counter() - started) * 1000),
            prompt_tokens=result.response.usage.prompt_tokens,
            completion_tokens=result.response.usage.completion_tokens,
        )
        return row
