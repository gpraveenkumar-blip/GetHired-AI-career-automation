"""Transparent resume-job matching.

Deterministic, explainable overlap analysis. This is deliberately NOT presented
as an ATS score and makes no claim about shortlisting.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List

from app.schemas.generation import MatchResult


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]", "", (value or "").lower())


def _contains(haystack: str, needle: str) -> bool:
    needle_n = _norm(needle)
    if not needle_n:
        return False
    return needle_n in _norm(haystack)


def rank_projects(profile: Any, keywords: Iterable[str], limit: int = 4) -> List[Dict[str, Any]]:
    keyword_list = [k for k in keywords if k]
    ranked = []
    for project in getattr(profile, "projects", []) or []:
        haystack = " ".join([
            project.name or "", project.description or "",
            " ".join(project.technologies or []), " ".join(project.highlights or []),
        ])
        score = sum(1 for keyword in keyword_list if _contains(haystack, keyword))
        ranked.append({
            "name": project.name,
            "description": project.description or "",
            "technologies": list(project.technologies or []),
            "highlights": list(project.highlights or []),
            "link": project.link,
            "relevance": score,
        })
    ranked.sort(key=lambda p: (-p["relevance"], p["name"]))
    return ranked[:limit]


def rank_skills(profile: Any, keywords: Iterable[str]) -> List[str]:
    skills = list(getattr(profile, "technical_skills", []) or [])
    keyword_list = [k for k in keywords if k]

    def score(skill: str) -> int:
        return sum(1 for keyword in keyword_list if _contains(skill, keyword) or _contains(keyword, skill))

    return sorted(skills, key=lambda s: (-score(s), s))


def match_profile_to_job(profile: Any, analysis: Dict[str, Any]) -> MatchResult:
    required = [s for s in (analysis.get("required_skills") or []) if s]
    preferred = [s for s in (analysis.get("preferred_skills") or []) if s]
    keywords = [k for k in (analysis.get("keywords") or []) if k]

    profile_text_parts = [
        getattr(profile, "headline", "") or "",
        getattr(profile, "summary", "") or "",
        " ".join(getattr(profile, "technical_skills", []) or []),
        " ".join(getattr(profile, "soft_skills", []) or []),
    ]
    for exp in getattr(profile, "experiences", []) or []:
        profile_text_parts.extend([exp.title or "", exp.company or "", exp.description or "",
                                   " ".join(exp.highlights or []), " ".join(exp.technologies or [])])
    for project in getattr(profile, "projects", []) or []:
        profile_text_parts.extend([project.name or "", project.description or "",
                                   " ".join(project.highlights or []), " ".join(project.technologies or [])])
    profile_text = " \n ".join(profile_text_parts)

    matched_required = [s for s in required if _contains(profile_text, s)]
    missing_required = [s for s in required if not _contains(profile_text, s)]
    matched_preferred = [s for s in preferred if _contains(profile_text, s)]
    matched_keywords = [k for k in keywords if _contains(profile_text, k)]

    required_score = (len(matched_required) / len(required)) if required else 0.0
    preferred_score = (len(matched_preferred) / len(preferred)) if preferred else 0.0
    keyword_score = (len(matched_keywords) / len(keywords)) if keywords else 0.0
    weighted = (required_score * 0.55) + (keyword_score * 0.3) + (preferred_score * 0.15)
    score = int(round(weighted * 100))

    relevant_projects = [
        p["name"] for p in rank_projects(profile, keywords or required, limit=5)
        if p["relevance"] > 0
    ][:3]

    recommendations: List[str] = []
    if missing_required:
        recommendations.append(
            "Add evidence for these required skills where you genuinely have them: "
            + ", ".join(missing_required[:6]) + "."
        )
    if matched_required:
        recommendations.append(
            "Make sure these matched skills appear in your most recent role's bullets: "
            + ", ".join(matched_required[:6]) + "."
        )
    if not getattr(profile, "summary", None):
        recommendations.append("Add a 2-3 line professional summary tailored to this role.")
    if relevant_projects:
        recommendations.append(
            "Lead with these projects, which overlap most with the posting: "
            + ", ".join(relevant_projects) + "."
        )
    if not recommendations:
        recommendations.append("Your profile already covers the posting's main requirements; tighten the wording.")

    explanation = (
        f"Matched {len(matched_required)} of {len(required)} required skills, "
        f"{len(matched_preferred)} of {len(preferred)} preferred skills and "
        f"{len(matched_keywords)} of {len(keywords)} keywords. "
        "The score weights required skills at 55%, keywords at 30% and preferred skills at 15%."
    )

    return MatchResult(
        match_score=max(0, min(100, score)),
        matched_skills=matched_required + [s for s in matched_preferred if s not in matched_required],
        missing_skills=missing_required,
        relevant_projects=relevant_projects,
        recommendations=recommendations,
        explanation=explanation,
    )
