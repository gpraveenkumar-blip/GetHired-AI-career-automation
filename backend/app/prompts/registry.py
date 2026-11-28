"""Prompt registry: prompts are addressed by key + version, never by provider."""
from __future__ import annotations

from typing import Dict, List

from app.prompts.base import PromptTemplate
from app.prompts.cover_letter.prompts import get_cover_letter_prompt
from app.prompts.extraction.prompts import get_extraction_prompt
from app.prompts.job_analysis.prompts import get_job_analysis_prompt
from app.prompts.portfolio.prompts import get_portfolio_prompt
from app.prompts.resume.prompts import ROLE_FOCUS, get_resume_prompt
from app.prompts.validation.prompts import get_fact_check_prompt

_STATIC: Dict[str, PromptTemplate] = {
    t.key: t
    for t in (
        get_cover_letter_prompt(),
        get_portfolio_prompt(),
        get_job_analysis_prompt(),
        get_extraction_prompt(),
        get_fact_check_prompt(),
    )
}
_STATIC.update({get_resume_prompt(role).key: get_resume_prompt(role) for role in ROLE_FOCUS})


def get_prompt(key: str) -> PromptTemplate:
    if key not in _STATIC:
        raise KeyError(f"Unknown prompt '{key}'")
    return _STATIC[key]


def list_prompts() -> List[dict]:
    return [{"key": t.key, "version": t.version, "rules": list(t.validation_rules)}
            for t in sorted(_STATIC.values(), key=lambda p: p.key)]


def prompt_version(key: str) -> str:
    return get_prompt(key).version
