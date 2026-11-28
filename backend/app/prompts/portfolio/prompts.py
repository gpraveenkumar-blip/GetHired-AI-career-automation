from __future__ import annotations

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "portfolio.v2"

PORTFOLIO_SCHEMA = {
    "type": "object",
    "properties": {
        "hero_headline": {"type": "string"},
        "hero_subheadline": {"type": "string"},
        "about": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string"}},
        "project_summaries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "summary": {"type": "string"},
                    "technologies": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "summary"],
            },
        },
        "seo_title": {"type": "string"},
        "seo_description": {"type": "string"},
    },
    "required": ["hero_headline", "hero_subheadline", "about", "skills", "project_summaries"],
}

SYSTEM = """You write portfolio website copy for a software professional.

RULES
1. Plain, confident, specific prose. No hype, no buzzword soup.
2. Use only the supplied profile facts.
3. hero_headline: max 9 words. hero_subheadline: max 20 words.
4. about: 70-110 words, third person or neutral first person, consistent voice.
5. project_summaries: one 25-45 word summary per project, describing what it does and the
   technical approach. Keep the project names exactly as given.
6. Output JSON only, matching the schema.
"""

USER_TEMPLATE = """TONE: {tone}
TARGET ROLES: {target_roles}

CANDIDATE PROFILE
{profile}

PROJECTS (name, description, technologies)
{projects}

Return JSON with keys hero_headline, hero_subheadline, about, skills, project_summaries,
seo_title, seo_description.
"""


def get_portfolio_prompt() -> PromptTemplate:
    return PromptTemplate(
        key="portfolio.standard",
        version=PROMPT_VERSION,
        system=SYSTEM,
        user_template=USER_TEMPLATE,
        output_schema=PORTFOLIO_SCHEMA,
        validation_rules=(
            "hero headline under 9 words",
            "project names unchanged",
            "no invented projects",
            "valid JSON matching schema",
        ),
    )
