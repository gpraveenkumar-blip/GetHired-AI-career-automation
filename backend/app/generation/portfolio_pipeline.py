"""Portfolio generation pipeline (content via AI, rendering via trusted templates)."""
from __future__ import annotations

import time
from typing import Dict

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ValidationError
from app.generation.context import profile_json, projects_json
from app.generation.renderers.portfolio_html import write_portfolio_bundle
from app.llm.interfaces import LLMRequest, Message
from app.llm.router import ModelRouter
from app.generation.validated_generation import generate_content
from app.models.generation import GeneratedPortfolio
from app.prompts.portfolio.prompts import get_portfolio_prompt
from app.schemas.generation import PortfolioContent, PortfolioGenerateRequest
from app.services.history import record_generation

VALID_TEMPLATES = {"minimal", "modern", "editorial"}


class PortfolioGenerationService:
    def __init__(self, session: AsyncSession, transport=None) -> None:
        self.session = session
        self.router = ModelRouter(session)
        self.transport = transport

    async def generate(self, user_id: str, profile, request: PortfolioGenerateRequest) -> GeneratedPortfolio:
        started = time.perf_counter()
        template = request.template if request.template in VALID_TEMPLATES else "minimal"
        if not (profile.projects or profile.experiences):
            raise ValidationError("Add at least one project or role to your profile before generating a portfolio.")

        prompt = get_portfolio_prompt()
        projects = [
            {"name": p.name, "description": p.description, "technologies": p.technologies}
            for p in profile.projects or []
        ]
        user_prompt = prompt.render(
            tone=request.tone,
            target_roles=", ".join(profile.target_roles or []) or profile.headline or "Software",
            profile=profile_json(profile),
            projects=projects_json(projects),
        )
        content, result = await generate_content(
            self.router, user_id=user_id, task="portfolio",
            system=prompt.system, prompt=user_prompt, schema=prompt.output_schema,
            model_cls=PortfolioContent, temperature=0.5, max_tokens=2000,
            transport=self.transport, provider_id=request.provider_id,
            model_override=request.model,
            semantic_check=lambda content: (
                None if (content.hero_headline and content.about)
                else "The portfolio needs a hero headline and an about section."),
        )
        payload: Dict = content.model_dump()
        if not payload.get("hero_headline"):
            payload["hero_headline"] = profile.headline or (profile.full_name or "Portfolio")
        if not payload.get("about"):
            payload["about"] = profile.summary or ""
        if not payload.get("skills"):
            payload["skills"] = list(profile.technical_skills or [])

        # Project names must come from the profile: drop anything invented.
        allowed = {(p.name or "").lower() for p in profile.projects or []}
        payload["project_summaries"] = [
            item for item in payload.get("project_summaries", [])
            if isinstance(item, dict) and (item.get("name") or "").lower() in allowed
        ]
        payload["skills"] = [
            s for s in payload.get("skills", [])
            if any(s.lower() in (p or "").lower() or (p or "").lower() in s.lower()
                   for p in (profile.technical_skills or []))
        ] or list(profile.technical_skills or [])[:20]

        row = GeneratedPortfolio(
            user_id=user_id, profile_id=profile.id,
            title=request.title or f"{profile.full_name or 'Professional'} — Portfolio",
            template=template, content=payload,
            provider_key=result.provider_key, model_id=result.model, prompt_version=prompt.version,
            status="completed",
        )
        self.session.add(row)
        await self.session.flush()

        base = settings.storage_path / "generated" / user_id
        html_path = base / f"portfolio_{row.id}.html"
        zip_path = base / f"portfolio_{row.id}.zip"
        write_portfolio_bundle(profile, payload, template, html_path, zip_path)
        row.html_path, row.zip_path = str(html_path), str(zip_path)
        await self.session.commit()
        await self.session.refresh(row)

        await record_generation(
            self.session, user_id=user_id, asset_type="portfolio", asset_id=row.id,
            task="portfolio", provider_key=result.provider_key, model_id=result.model,
            prompt_version=prompt.version, latency_ms=int((time.perf_counter() - started) * 1000),
            prompt_tokens=result.response.usage.prompt_tokens,
            completion_tokens=result.response.usage.completion_tokens,
        )
        return row
