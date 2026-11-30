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
        "email": profile.email,
        "phone": profile.phone,
        "headline": profile.headline,
        "summary": _clip(profile.summary, 2000),
        "career_objective": _clip(getattr(profile, "career_objective", None), 1200),
        "location": profile.location,
        "linkedin": profile.linkedin,
        "github": profile.github,
        "portfolio_url": profile.portfolio_url,
        "social_links": dict(profile.social_links or {}),
        "experience_level": profile.experience_level,
        "technical_skills": list(profile.technical_skills or []),
        "soft_skills": list(profile.soft_skills or []),
        "target_roles": list(profile.target_roles or []),
        "achievements": list(profile.achievements or [])[:10],
        "workshops_presentations": list(getattr(profile, "workshops_presentations", None) or [])[:10],
        "extracurricular": list(getattr(profile, "extracurricular", None) or [])[:8],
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
                "name": p.name, "role": getattr(p, "role", None), "description": _clip(p.description),
                "highlights": [h for h in (p.highlights or []) if h][:6],
                "technologies": list(p.technologies or []), "link": p.link,
                "start_date": p.start_date, "end_date": p.end_date,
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
