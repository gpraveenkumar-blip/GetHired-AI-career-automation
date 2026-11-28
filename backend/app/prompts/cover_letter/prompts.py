from __future__ import annotations

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "cover_letter.v2"

COVER_LETTER_SCHEMA = {
    "type": "object",
    "properties": {
        "greeting": {"type": "string"},
        "paragraphs": {"type": "array", "items": {"type": "string"}},
        "closing": {"type": "string"},
        "signature": {"type": "string"},
    },
    "required": ["greeting", "paragraphs", "closing"],
}

SYSTEM = """You write concise, specific cover letters for one job at one company.

RULES
1. 3-4 paragraphs, 220-320 words total. No fluff, no "I am writing to apply".
2. Use only facts present in the candidate profile and the resume content supplied.
3. Never invent achievements, employers, metrics or familiarity with the company beyond the posting.
4. Reference two or three concrete, relevant pieces of evidence.
5. Sound like a thoughtful engineer, not a template.
6. Output JSON only: greeting, paragraphs, closing, signature.
"""

USER_TEMPLATE = """ROLE: {job_title}
COMPANY: {company}
TONE: {tone}

JOB DESCRIPTION
{job_description}

CANDIDATE PROFILE
{profile}

RESUME CONTENT (already generated, same candidate)
{resume}

Return JSON with keys greeting, paragraphs (array of strings), closing, signature.
"""


def get_cover_letter_prompt() -> PromptTemplate:
    return PromptTemplate(
        key="cover_letter.standard",
        version=PROMPT_VERSION,
        system=SYSTEM,
        user_template=USER_TEMPLATE,
        output_schema=COVER_LETTER_SCHEMA,
        validation_rules=(
            "220-320 words",
            "no fabricated facts",
            "mentions the company and role",
            "valid JSON matching schema",
        ),
    )
