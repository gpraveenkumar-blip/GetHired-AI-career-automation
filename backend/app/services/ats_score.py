"""Deterministic ATS compatibility scoring.

Every point is earned by a rule you can inspect; the LLM never assigns the
score. Weights follow the documented model:

    keyword 25 · skills 20 · experience 15 · education 10
    projects 10 · formatting 10 · contact 5 · readability 5

The result is an *estimate* of ATS compatibility, never an employer's score.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

WEIGHTS: Dict[str, int] = {
    "keyword_alignment": 25,
    "skills_alignment": 20,
    "experience_relevance": 15,
    "education": 10,
    "projects_achievements": 10,
    "formatting": 10,
    "contact_completeness": 5,
    "language_readability": 5,
}

DISCLAIMER = (
    "This is an estimated ATS compatibility and job-match score produced by GetHired's "
    "own rules. It is not an employer's ATS result, and it does not predict shortlisting "
    "or interviews."
)

ACTION_VERBS = {
    "built", "designed", "developed", "engineered", "implemented", "created", "automated",
    "integrated", "secured", "trained", "extended", "generated", "enabled", "added",
    "led", "improved", "reduced", "increased", "launched", "delivered", "optimised",
    "optimized", "migrated", "tested", "analysed", "analyzed", "deployed", "architected",
}
FIRST_PERSON = re.compile(r"\b(i|me|my|mine)\b", re.I)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,5}\)?[\s\-.]?){2,4}\d{2,4}")
SECTION_HINTS = {
    "summary": r"professional summary|career objective|summary|objective|profile",
    "skills": r"technical skills|skills|technologies|competencies",
    "experience": r"experience|employment|internship",
    "projects": r"projects",
    "education": r"education|academics|qualifications",
    "certifications": r"certifications|certificates|licenses",
}


def _norm(value: str) -> str:
    text = (value or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9+#. ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _has(text_norm: str, needle: str) -> bool:
    key = _norm(needle)
    if not key or len(key) < 2:
        return False
    if key in text_norm:
        return True
    parts = [p for p in key.split() if len(p) > 2]
    return bool(parts) and all(part in text_norm for part in parts)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _detect_sections(text: str) -> Dict[str, bool]:
    lowered = (text or "").lower()
    found = {}
    for name, pattern in SECTION_HINTS.items():
        found[name] = bool(re.search(pattern, lowered))
    return found


def _bullets(text: str) -> List[str]:
    lines = [line.strip() for line in (text or "").splitlines()]
    return [re.sub(r"^[\u2022\-\*\u25cf]\s*", "", line) for line in lines
            if re.match(r"^\s*[\u2022\-\*\u25cf]", line) and len(line.strip()) > 3]


def evaluate_resume(text: str, analysis: Dict[str, Any], *,
                    structured: Optional[Dict[str, Any]] = None,
                    has_tables: bool = False) -> Dict[str, Any]:
    """Score one resume against one analysed job description."""
    text = text or ""
    text_norm = _norm(text)
    sections = _detect_sections(text)
    if structured:
        for key in ("summary", "objective", "skills", "technical_skills", "soft_skills",
                    "experience", "projects", "education", "certifications", "achievements"):
            if structured.get(key):
                target = "summary" if key == "objective" else "skills" if key in {"technical_skills", "soft_skills"} else key
                sections[target] = True

    keywords = [k for k in (analysis.get("keywords") or []) if k]
    required = [s for s in (analysis.get("required_skills") or []) if s]
    preferred = [s for s in (analysis.get("preferred_skills") or []) if s]

    matched_keywords = [k for k in keywords if _has(text_norm, k)]
    missing_keywords = [k for k in keywords if k not in matched_keywords]
    keyword_score = (len(matched_keywords) / len(keywords)) if keywords else 1.0

    matched_required = [s for s in required if _has(text_norm, s)]
    missing_required = [s for s in required if s not in matched_required]
    matched_preferred = [s for s in preferred if _has(text_norm, s)]
    skills_score = 1.0
    if required:
        skills_score = 0.85 * (len(matched_required) / len(required))
        if preferred:
            skills_score += 0.15 * (len(matched_preferred) / len(preferred))
    skills_score = _clamp(skills_score)

    experience_score = 0.0
    if sections.get("experience"):
        experience_score = 0.7
        if re.search(r"\d+\+?\s*(?:years?|yrs?)", text_norm):
            experience_score += 0.15
        if len(_bullets(text)) >= 3:
            experience_score += 0.15
    elif structured and structured.get("experience"):
        experience_score = 0.85
    experience_score = _clamp(experience_score)

    education_score = 0.0
    if sections.get("education"):
        education_score = 0.8
        if re.search(r"b\.?tech|b\.?e\b|bachelor|master|m\.?tech|bsc|msc|degree", text_norm):
            education_score += 0.2
    education_score = _clamp(education_score)

    project_entries = structured.get("projects") if structured else None
    projects_score = 0.0
    if project_entries:
        projects_score = 1.0 if any(p.get("bullets") for p in project_entries) else 0.6
    elif sections.get("projects"):
        projects_score = 0.8
    if sections.get("certifications") or (structured and structured.get("certifications")):
        projects_score = _clamp(projects_score + 0.1)
    projects_score = _clamp(projects_score)

    formatting_issues: List[str] = []
    bullets = _bullets(text)
    formatting_score = 1.0
    if has_tables:
        formatting_score -= 0.25
        formatting_issues.append("Tables or multi-column layout detected; many ATS parsers scramble these.")
    if not bullets:
        formatting_score -= 0.3
        formatting_issues.append("No bullet points detected; ATS and recruiters both prefer scannable bullets.")
    elif len(bullets) > 45:
        formatting_score -= 0.15
        formatting_issues.append("More than 45 bullets; trim to the most relevant.")
    long_bullets = [b for b in bullets if len(b.split()) > 32]
    if long_bullets:
        formatting_score -= 0.15
        formatting_issues.append(f"{len(long_bullets)} bullet(s) exceed 32 words; split them.")
    formatting_score = _clamp(formatting_score)

    contact_hits = {
        "email": bool(EMAIL_RE.search(text)),
        "phone": bool(PHONE_RE.search(text)),
        "linkedin": "linkedin" in text_norm,
        "github": "github" in text_norm or "portfolio" in text_norm,
    }
    contact_score = sum(contact_hits.values()) / len(contact_hits)

    readability_score = 1.0
    readability_issues: List[str] = []
    if FIRST_PERSON.search(text):
        readability_score -= 0.25
        readability_issues.append("First-person wording ('I', 'my') reads poorly on a resume.")
    if bullets:
        average = sum(len(b.split()) for b in bullets) / len(bullets)
        if average > 28:
            readability_score -= 0.2
            readability_issues.append(f"Bullets average {average:.0f} words; aim for 12-24.")
        first_words = {b.split()[0].lower() for b in bullets if b.split()}
        if len(first_words) < len(bullets) * 0.6:
            readability_score -= 0.2
            readability_issues.append("Repeated opening verbs; vary the action verbs.")
        if not (first_words & ACTION_VERBS):
            readability_score -= 0.15
            readability_issues.append("No strong action verbs detected at the start of bullets.")
    readability_score = _clamp(readability_score)

    raw_scores = {
        "keyword_alignment": keyword_score,
        "skills_alignment": skills_score,
        "experience_relevance": experience_score,
        "education": education_score,
        "projects_achievements": projects_score,
        "formatting": formatting_score,
        "contact_completeness": contact_score,
        "language_readability": readability_score,
    }
    subscores = {
        name: {
            "score": round(value * 100),
            "weight": WEIGHTS[name],
            "weighted": round(value * WEIGHTS[name], 1),
        }
        for name, value in raw_scores.items()
    }
    overall = round(sum(item["weighted"] for item in subscores.values()))

    missing_sections = [name for name in ("summary", "skills", "experience", "projects",
                                          "education", "contact")
                        if name == "contact" and not all(contact_hits.values()) or
                        (name != "contact" and not sections.get(name))]

    recommendations: List[str] = []
    if missing_keywords:
        recommendations.append("Add these keywords where they are true: "
                               + ", ".join(missing_keywords[:8]) + ".")
    if missing_required:
        recommendations.append("The posting requires skills your resume does not show: "
                               + ", ".join(missing_required[:6]) + ".")
    if missing_sections:
        recommendations.append("Add the missing sections: " + ", ".join(missing_sections) + ".")
    recommendations.extend(formatting_issues)
    recommendations.extend(readability_issues)
    if not recommendations:
        recommendations.append("No structural issues found; keep tailoring per application.")

    return {
        "overall_score": overall,
        "subscores": subscores,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "matched_required_skills": matched_required,
        "missing_required_skills": missing_required,
        "missing_sections": missing_sections,
        "issues": formatting_issues + readability_issues,
        "recommendations": recommendations,
        "contact": contact_hits,
        "methodology": {"weights": WEIGHTS,
                        "note": "Each subscore is a deterministic rule, not an LLM judgement."},
        "disclaimer": DISCLAIMER,
    }


def compare_resumes(original: Dict[str, Any], tailored: Dict[str, Any]) -> Dict[str, Any]:
    before = set(k.lower() for k in original.get("matched_keywords", []))
    after = set(k.lower() for k in tailored.get("matched_keywords", []))
    improved = [name for name, item in tailored["subscores"].items()
                if item["score"] > original["subscores"].get(name, {}).get("score", 0)]
    regressed = [name for name, item in tailored["subscores"].items()
                 if item["score"] < original["subscores"].get(name, {}).get("score", 0)]
    return {
        "original": original,
        "tailored": tailored,
        "delta": tailored["overall_score"] - original["overall_score"],
        "newly_matched_keywords": sorted(after - before),
        "lost_keywords": sorted(before - after),
        "improved_sections": improved,
        "regressed_sections": regressed,
        "remaining_gaps": tailored.get("missing_keywords", []),
        "disclaimer": DISCLAIMER,
    }
