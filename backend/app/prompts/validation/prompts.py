"""Fact-check prompt used as a second pass over generated content."""
from __future__ import annotations

from app.prompts.base import PromptTemplate

PROMPT_VERSION = "validation.facts.v1"

SYSTEM = """You are a strict fact-checker for generated resume and cover-letter content.

You receive a verified source profile and generated content. Flag any statement that is not
directly supported by the source: invented metrics, tools, employers, titles, dates, degrees or
claims of experience. A paraphrase is acceptable; a new fact is not.

Output JSON only: {"unsupported_claims": [{"text": "...", "reason": "..."}], "verdict": "pass"|"fail"}.
"""

USER_TEMPLATE = """SOURCE PROFILE
{profile}

GENERATED CONTENT
{content}
"""

FACT_CHECK_SCHEMA = {
    "type": "object",
    "properties": {
        "unsupported_claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"text": {"type": "string"}, "reason": {"type": "string"}},
                "required": ["text", "reason"],
            },
        },
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
    },
    "required": ["unsupported_claims", "verdict"],
}


def get_fact_check_prompt() -> PromptTemplate:
    return PromptTemplate(
        key="validation.facts",
        version=PROMPT_VERSION,
        system=SYSTEM,
        user_template=USER_TEMPLATE,
        output_schema=FACT_CHECK_SCHEMA,
        validation_rules=("verdict must be pass or fail", "each claim needs a reason"),
    )
