from __future__ import annotations

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "job_analysis.v2"

SYSTEM = """You analyse job descriptions for a resume-matching engine.

RULES
1. Extract only what the posting states. Do not add typical requirements that are absent.
2. Normalise skill names to their common form (e.g. "Postgres" -> "PostgreSQL").
3. keywords: the 12-20 terms an ATS is most likely to match on.
4. responsibilities: at most 8, each under 20 words, paraphrased.
5. Output JSON only.
"""

USER_TEMPLATE = """JOB TITLE: {job_title}
COMPANY: {company}

JOB DESCRIPTION
{description}

Return JSON with keys: role_summary, required_skills, preferred_skills, responsibilities,
experience_requirements, keywords, seniority, education_requirements.
"""

JOB_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "role_summary": {"type": "string"},
        "required_skills": {"type": "array", "items": {"type": "string"}},
        "preferred_skills": {"type": "array", "items": {"type": "string"}},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
        "experience_requirements": {"type": "string"},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "seniority": {"type": ["string", "null"]},
        "education_requirements": {"type": ["string", "null"]},
    },
    "required": ["required_skills", "keywords", "responsibilities"],
}


def get_job_analysis_prompt() -> PromptTemplate:
    return PromptTemplate(
        key="job_analysis.standard",
        version=PROMPT_VERSION,
        system=SYSTEM,
        user_template=USER_TEMPLATE,
        output_schema=JOB_ANALYSIS_SCHEMA,
        validation_rules=("only stated requirements", "normalised skill names", "valid JSON"),
    )
