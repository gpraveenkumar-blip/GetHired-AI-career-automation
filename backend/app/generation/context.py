"""Serialize a career profile into compact, prompt-safe context."""
from __future__ import annotations

import json
from typing import Any, Dict, List

MAX_FIELD = 1200


def _clip(value: Any, limit: int = MAX_FIELD) -> str:
    return (str(value or "")[:limit]).strip()


def profile_to_dict(profile) -> Dict[str, Any]:
    return {
        "full_name": profile.full_name,
        "headline": profile.headline,
        "summary": _clip(profile.summary, 2000),
        "location": profile.location,
        "experience_level": profile.experience_level,
        "technical_skills": list(profile.technical_skills or []),
        "soft_skills": list(profile.soft_skills or []),
        "target_roles": list(profile.target_roles or []),
        "achievements": list(profile.achievements or [])[:10],
        "education": [
            {
                "institution": e.institution, "degree": e.degree, "field": e.field_of_study,
                "start": e.start_date, "end": e.end_date, "grade": e.grade,
            }
            for e in (profile.education or [])
        ],
        "experiences": [
            {
                "kind": x.kind, "company": x.company, "title": x.title,
                "start": x.start_date, "end": x.end_date, "is_current": x.is_current,
                "description": _clip(x.description),
                "highlights": [h for h in (x.highlights or []) if h][:8],
                "technologies": list(x.technologies or []),
            }
            for x in (profile.experiences or [])
        ],
        "projects": [
            {
                "name": p.name, "description": _clip(p.description),
                "highlights": [h for h in (p.highlights or []) if h][:6],
                "technologies": list(p.technologies or []), "link": p.link,
            }
            for p in (profile.projects or [])
        ],
        "certifications": [
            {"name": c.name, "issuer": c.issuer, "date": c.issue_date}
            for c in (profile.certifications or [])
        ],
    }


def profile_json(profile) -> str:
    return json.dumps(profile_to_dict(profile), ensure_ascii=False, indent=1)


def projects_json(projects: List[Dict[str, Any]]) -> str:
    return json.dumps(projects, ensure_ascii=False, indent=1)


def profile_fact_text(profile) -> str:
    """All profile text, used by the fact guard to validate numeric claims."""
    data = profile_to_dict(profile)
    return json.dumps(data, ensure_ascii=False)


def build_job_analysis_context(analysis: Dict[str, Any]) -> str:
    return json.dumps({
        "role_summary": analysis.get("role_summary", ""),
        "required_skills": analysis.get("required_skills", []),
        "preferred_skills": analysis.get("preferred_skills", []),
        "responsibilities": analysis.get("responsibilities", []),
        "experience_requirements": analysis.get("experience_requirements", ""),
        "keywords": analysis.get("keywords", []),
        "seniority": analysis.get("seniority"),
    }, ensure_ascii=False, indent=1)
