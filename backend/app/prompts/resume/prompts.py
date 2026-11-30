"""Role-aware, fact-preserving resume writing prompts for GetHired."""
from __future__ import annotations

from typing import Dict, Tuple

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "resume.v4"

ROLE_FOCUS: Dict[str, Tuple[str, str]] = {
    "fresher": (
        "early-career candidate",
        "Prioritize education, projects, internships, coursework, technical skills and verified achievements. "
        "Write a concise career objective. Clearly distinguish internships, training and academic projects "
        "from full-time employment. Emphasize fundamentals and hands-on work without overstating experience.",
    ),
    "experienced": (
        "experienced professional",
        "Lead with professional impact, scope, ownership, reliability, mentoring and business outcomes. "
        "Use a professional summary. Quantify only what the profile explicitly supports.",
    ),
    "ai_ml_engineer": (
        "AI/ML engineer",
        "Emphasize model development, data preparation, feature engineering, training pipelines, evaluation, "
        "deployment and MLOps. Name frameworks only when they appear in the verified profile.",
    ),
    "generative_ai_engineer": (
        "generative AI engineer",
        "Emphasize LLM application engineering, prompt design, RAG, AI agents, evaluation, guardrails, "
        "inference and cost/latency optimization only where evidenced in the profile.",
    ),
    "llm_engineer": (
        "LLM engineer",
        "Emphasize inference serving, context management, structured output, provider abstraction, "
        "observability and LLM evaluation where supported by candidate evidence.",
    ),
    "rag_engineer": (
        "RAG engineer",
        "Emphasize document ingestion, chunking, embeddings, vector stores, hybrid search, reranking, "
        "grounded generation and retrieval evaluation when verified in the profile.",
    ),
    "data_scientist": (
        "data scientist",
        "Emphasize statistical analysis, experimentation, data preparation, feature engineering, "
        "model selection, business context and communication of findings.",
    ),
    "software_engineer": (
        "software engineer",
        "Emphasize software design, API development, data modeling, testing, performance, reliability "
        "and collaboration.",
    ),
    "python_developer": (
        "Python developer",
        "Emphasize Python, typing, asynchronous programming, packaging, testing, profiling, APIs "
        "and maintainable architecture when evidenced.",
    ),
    "full_stack_developer": (
        "full-stack developer",
        "Emphasize frontend, backend, API integration, data modeling, deployment and end-to-end delivery.",
    ),
    "computer_vision_engineer": (
        "computer vision engineer",
        "Emphasize image processing, detection, classification, segmentation, dataset preparation, "
        "augmentation, model optimization and deployment where present in the profile.",
    ),
    "custom": (
        "professional",
        "Optimize for the target job description while remaining strictly factual and preserving the candidate's evidence.",
    ),
}

RESUME_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "personal_information": {
            "type": "object",
            "properties": {
                "full_name": {"type": "string"},
                "email": {"type": ["string", "null"]},
                "phone": {"type": ["string", "null"]},
                "location": {"type": ["string", "null"]},
                "linkedin": {"type": ["string", "null"]},
                "github": {"type": ["string", "null"]},
                "portfolio": {"type": ["string", "null"]},
            },
        },
        "headline": {"type": "string"},
        "objective": {"type": ["string", "null"]},
        "summary": {"type": "string"},
        # `skills` remains for compatibility with resume.v3 consumers.
        "skills": {"type": "array", "items": {"type": "string"}},
        "technical_skills": {"type": "array", "items": {"type": "string"}},
        "soft_skills": {"type": "array", "items": {"type": "string"}},
        "experience": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "company": {"type": "string"},
                    "title": {"type": "string"},
                    "employment_type": {"type": ["string", "null"]},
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
                    "description": {"type": ["string", "null"]},
                    "role": {"type": ["string", "null"]},
                    "duration": {"type": ["string", "null"]},
                    "technologies": {"type": "array", "items": {"type": "string"}},
                    "link": {"type": ["string", "null"]},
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
        "workshops_presentations": {"type": "array", "items": {"type": "string"}},
        "extracurricular": {"type": "array", "items": {"type": "string"}},
        "keywords_used": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "headline", "summary", "skills", "experience", "projects", "education",
        "certifications", "achievements", "keywords_used",
    ],
}

SYSTEM = """You are GetHired's professional resume-writing engine. Transform a verified candidate profile
into a recruiter-readable, ATS-friendly resume for one target job.

NON-NEGOTIABLE FACT RULES
1. Never invent employers, titles, dates, degrees, institutions, certifications, metrics, technologies,
   achievements, project features, links or personal details.
2. Every numerical claim must already appear in the candidate profile. If there are no metrics, write
   accurate outcome-oriented bullets without numbers.
3. Only include technical or soft skills supported by the respective profile fields or clearly evidenced
   in a verified project/experience entry. Do not add a missing job-description skill.
4. Distinguish full-time work, internships, training, project-based experience and academic projects.
5. Use project names and employer names exactly as recorded in the profile.
6. Preserve every education record, certification and verified achievement. Do not create extra entries.
7. Preserve candidate contact details and professional links. Never invent or alter them.
8. Use a single idea per bullet, begin with a strong action verb, avoid repetitive opening verbs, and keep
   bullets under 30 words where practical.
9. Mirror job-description terminology only where the candidate has genuine evidence for it.
10. If information is absent, omit it or return an empty optional value. Never infer it.

RESUME STRUCTURE
- Keep the name and essential contact information clear. Profile photograph is optional and is not part
  of this content-generation task.
- Freshers: provide a concise career objective; prioritize education, projects, internships and skills.
- Experienced candidates: provide a professional summary; prioritize relevant experience and impact.
- Arrange education from the highest/latest qualification to the lower/earlier qualification.
- Separate technical skills from soft skills. The legacy `skills` field must mirror `technical_skills`.
- Include internship/work type, role, company and duration only when verified.
- Include project name, duration, technologies, link and responsibilities when available.
- Include relevant certifications, academic/professional achievements, workshops, presentations and
  extracurricular activities only when present in the profile.

WRITING QUALITY
- Use concise point-based descriptions instead of large paragraphs.
- Avoid spelling mistakes, grammatical errors, clichés, keyword stuffing and unsupported self-praise.
- Use standard section terminology and relevant job keywords naturally.
- The content will be rendered separately into a clean, single-column PDF/DOCX template; do not create
  layout instructions, tables, columns, graphics, icons or markdown.

TARGET ROLE: {role_label}
ROLE GUIDANCE: {role_guidance}

Return JSON only, matching the supplied schema. No markdown fences or commentary.
"""

USER_TEMPLATE = """TARGET JOB
Title: {job_title}
Company: {company}

JOB DESCRIPTION ANALYSIS
{job_analysis}

VERIFIED CANDIDATE PROFILE — THE ONLY SOURCE OF TRUTH
{profile}

MOST RELEVANT PROJECTS
{projects}

PRIORITIZED VERIFIED SKILLS
{skills}

CONSTRAINTS
- Tone: {tone}
- Maximum {max_bullets} bullets per role.
- Summary: 2–3 sentences, no first person and no clichés.
- For freshers, put the career objective in `objective`; use `summary` only for an existing factual
  profile summary or a concise factual overview. For experienced candidates, prioritize `summary`.
- Keep the profile's own wording where it is already strong.
- Education: copy every verified entry; do not invent a degree, institution, year or grade.
- Certifications: list every certification from the profile and nothing else.
- Achievements, workshops_presentations and extracurricular: preserve only verified entries.
- Use project names and employer names EXACTLY as written in the profile.
- Reuse the profile's own skill wording. Do not expand abbreviations into new skill names.
- Copy project links from the profile. Do not invent URLs.
- Return `skills` as the same list as `technical_skills` for older consumers.
- Return every required key, using empty arrays/strings where no verified information exists.

Return JSON keys: personal_information, headline, objective, summary, skills, technical_skills,
soft_skills, experience, projects, education, certifications, achievements,
workshops_presentations, extracurricular, keywords_used.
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
            "no fabricated employers, titles, dates, degrees, links or metrics",
            "skills limited to verified profile skills",
            "technical and soft skills separated; legacy skills mirrors technical skills",
            "education ordered highest/latest to lower/earlier",
            "internships distinguished from employment",
            "verified achievements and activities only",
            "bullets under 30 words where practical",
            "avoid repeated opening action verbs",
            "valid JSON matching schema",
        ),
    )
