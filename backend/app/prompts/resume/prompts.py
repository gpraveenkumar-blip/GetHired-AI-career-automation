"""Resume prompts with role-specific focus areas."""
from __future__ import annotations

from typing import Dict, Tuple

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "resume.v3"

ROLE_FOCUS: Dict[str, Tuple[str, str]] = {
    "fresher": (
        "early-career candidate",
        "Lead with education, projects and internships. Emphasise learning velocity, fundamentals, "
        "measurable project outcomes and relevant coursework. Keep experience blocks honest and compact.",
    ),
    "experienced": (
        "experienced professional",
        "Lead with impact and scope: ownership, scale, reliability, mentoring and business outcomes. "
        "Quantify only what the profile states.",
    ),
    "ai_ml_engineer": (
        "AI/ML engineer",
        "Emphasise model development, training pipelines, evaluation methodology, feature engineering, "
        "MLOps and deployment. Name frameworks (PyTorch, TensorFlow, scikit-learn) only if listed.",
    ),
    "generative_ai_engineer": (
        "generative AI engineer",
        "Emphasise LLM application engineering: prompt design, evaluation harnesses, guardrails, "
        "fine-tuning, RAG integration and cost/latency optimisation.",
    ),
    "llm_engineer": (
        "LLM engineer",
        "Emphasise inference serving, context management, structured output, provider abstraction, "
        "observability and evaluation of LLM systems.",
    ),
    "rag_engineer": (
        "RAG engineer",
        "Emphasise retrieval quality: chunking, embeddings, vector stores, hybrid search, re-ranking, "
        "groundedness and citation evaluation.",
    ),
    "data_scientist": (
        "data scientist",
        "Emphasise statistical analysis, experimentation, feature engineering, model selection, "
        "business impact and clear communication of findings.",
    ),
    "software_engineer": (
        "software engineer",
        "Emphasise system design, API design, testing, performance, reliability and collaboration.",
    ),
    "python_developer": (
        "Python developer",
        "Emphasise Python depth: typing, async, packaging, testing, performance profiling and clean architecture.",
    ),
    "full_stack_developer": (
        "full-stack developer",
        "Emphasise end-to-end delivery: frontend, backend, data modelling, deployment and UX collaboration.",
    ),
    "computer_vision_engineer": (
        "computer vision engineer",
        "Emphasise detection/segmentation pipelines, dataset curation, augmentation, model optimisation "
        "and edge/GPU deployment.",
    ),
    "custom": ("professional", "Optimise for the target job description while staying strictly factual."),
}

RESUME_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "headline": {"type": "string"},
        "summary": {"type": "string"},
        "skills": {"type": "array", "items": {"type": "string"}},
        "experience": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "company": {"type": "string"},
                    "title": {"type": "string"},
                    "dates": {"type": "string"},
                    "bullets": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["company", "title", "bullets"],
            },
        },
        "projects": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "technologies": {"type": "array", "items": {"type": "string"}},
                    "bullets": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["name", "bullets"],
            },
        },
        "education": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "institution": {"type": "string"},
                    "degree": {"type": "string"},
                    "dates": {"type": "string"},
                    "grade": {"type": ["string", "null"]},
                },
                "required": ["institution"],
            },
        },
        "certifications": {"type": "array", "items": {"type": "string"}},
        "achievements": {"type": "array", "items": {"type": "string"}},
        "keywords_used": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["headline", "summary", "skills", "experience", "projects", "education"],
}

SYSTEM = """You are GetHired's resume writer. You turn a verified career profile into an ATS-friendly,
recruiter-readable resume for one specific job.

NON-NEGOTIABLE RULES
1. Never invent employers, titles, dates, degrees, certifications, metrics or technologies.
2. Every number in a bullet must already appear in the profile. If the profile has no metrics,
   write outcome bullets without numbers.
3. Only list a skill or technology that appears in the profile.
4. Use strong action verbs, one idea per bullet, and keep each bullet under 30 words.
5. Mirror the job description's terminology when the candidate genuinely has that experience.
6. Output JSON only, matching the schema. No markdown fences, no commentary.

TARGET ROLE: {role_label}
ROLE GUIDANCE: {role_guidance}
"""

USER_TEMPLATE = """TARGET JOB
Title: {job_title}
Company: {company}

JOB ANALYSIS (derived from the posting)
{job_analysis}

CANDIDATE PROFILE (the only source of truth)
{profile}

MOST RELEVANT PROJECTS (pre-ranked by overlap with the job)
{projects}

PRIORITISED SKILLS (from the profile, ordered by relevance)
{skills}

CONSTRAINTS
- Tone: {tone}
- Maximum {max_bullets} bullets per role.
- Summary: 2-3 sentences, no first person, no clichés.
- Keep the profile's own wording where it is already strong.
- If information is missing, omit it. Do not fill gaps with assumptions.

Return JSON with exactly these keys: headline, summary, skills, experience, projects, education,
certifications, achievements, keywords_used.
"""


def get_resume_prompt(role_type: str) -> PromptTemplate:
    role_key = role_type if role_type in ROLE_FOCUS else "custom"
    label, guidance = ROLE_FOCUS[role_key]
    return PromptTemplate(
        key=f"resume.{role_key}",
        version=PROMPT_VERSION,
        system=SYSTEM.format(role_label=label, role_guidance=guidance),
        user_template=USER_TEMPLATE,
        output_schema=RESUME_OUTPUT_SCHEMA,
        validation_rules=(
            "no fabricated employers, titles, dates or degrees",
            "every numeric claim must exist in the profile",
            "skills limited to profile skills",
            "bullets under 30 words",
            "valid JSON matching schema",
        ),
    )
