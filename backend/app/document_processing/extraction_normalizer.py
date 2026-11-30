"""Normalize + validate extracted data. Never invent values that are not present."""
from __future__ import annotations

import re
from typing import Any, Dict, List

from app.schemas.extraction import ExtractedResume

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s\-.]?)?(?:\(?\d{2,5}\)?[\s\-.]?){2,4}\d{2,4}")
URL_RE = re.compile(r"https?://[^\s)>\]]+")
SKILL_SPLIT_RE = re.compile(r"[,;|•·\u2022]|\s{2,}")


def clean_str(value: Any, max_len: int = 2000) -> str | None:
    if value is None:
        return None
    text = re.sub(r"\s+", " ", str(value)).strip(" -•·|\t")
    if not text:
        return None
    return text[:max_len]


def dedupe(items: List[str], *, lowercase: bool = False) -> List[str]:
    seen = set()
    out = []
    for item in items:
        text = clean_str(item, 120)
        if not text:
            continue
        key = text.lower() if lowercase else text
        if key in seen:
            continue
        seen.add(key)
        out.append(text)
    return out


def normalize_extraction(raw: Dict[str, Any], text: str) -> ExtractedResume:
    data = dict(raw or {})
    # Contact details are only accepted if they literally occur in the document.
    email = clean_str(data.get("email"))
    if email and email.lower() not in text.lower():
        found = EMAIL_RE.search(text)
        email = found.group(0) if found else None
    phone = clean_str(data.get("phone"))
    digits = re.sub(r"\D", "", phone or "")
    if phone and (len(digits) < 7 or digits not in re.sub(r"\D", "", text)):
        phone = None

    skills = dedupe([clean_str(s, 60) or "" for s in (data.get("technical_skills") or [])], lowercase=True)
    # Drop skills that do not appear anywhere in the source text (anti-hallucination).
    lowered = text.lower()
    verified_skills = [s for s in skills if s.lower() in lowered] or skills

    education = []
    for item in data.get("education") or []:
        if not isinstance(item, dict):
            continue
        institution = clean_str(item.get("institution"), 250)
        if not institution:
            continue
        education.append({
            "institution": institution,
            "degree": clean_str(item.get("degree"), 200),
            "field_of_study": clean_str(item.get("field_of_study"), 200),
            "start_date": clean_str(item.get("start_date"), 20),
            "end_date": clean_str(item.get("end_date"), 20),
            "grade": clean_str(item.get("grade"), 50),
            "location": clean_str(item.get("location"), 200),
            "details": clean_str(item.get("details"), 1000),
        })

    experiences = []
    for item in data.get("experiences") or []:
        if not isinstance(item, dict):
            continue
        company = clean_str(item.get("company"), 250)
        title = clean_str(item.get("title"), 250)
        if not company and not title:
            continue
        raw_kind = str(item.get("kind", "work")).strip().lower().replace(" ", "_").replace("-", "_")
        supported_kinds = {"work", "internship", "paid_internship", "unpaid_internship",
                           "ppo_internship", "training", "project_based"}
        kind = raw_kind if raw_kind in supported_kinds else (
            "internship" if raw_kind.startswith("intern") else "work"
        )
        highlights = dedupe([clean_str(h, 400) or "" for h in (item.get("highlights") or [])])
        experiences.append({
            "kind": kind,
            "company": company or "",
            "title": title or "",
            "location": clean_str(item.get("location"), 200),
            "start_date": clean_str(item.get("start_date"), 20),
            "end_date": clean_str(item.get("end_date"), 20),
            "is_current": bool(item.get("is_current")),
            "description": clean_str(item.get("description"), 2000),
            "highlights": highlights,
            "technologies": dedupe([clean_str(t, 60) or "" for t in (item.get("technologies") or [])]),
        })

    projects = []
    for item in data.get("projects") or []:
        if not isinstance(item, dict):
            continue
        name = clean_str(item.get("name"), 250)
        if not name:
            continue
        projects.append({
            "name": name,
            "role": clean_str(item.get("role"), 160),
            "description": clean_str(item.get("description"), 2000),
            "highlights": dedupe([clean_str(h, 400) or "" for h in (item.get("highlights") or [])]),
            "technologies": dedupe([clean_str(t, 60) or "" for t in (item.get("technologies") or [])]),
            "link": clean_str(item.get("link"), 400),
            "start_date": clean_str(item.get("start_date"), 20),
            "end_date": clean_str(item.get("end_date"), 20),
        })

    certifications = []
    for item in data.get("certifications") or []:
        if not isinstance(item, dict):
            continue
        name = clean_str(item.get("name"), 250)
        if not name:
            continue
        certifications.append({
            "name": name,
            "issuer": clean_str(item.get("issuer"), 250),
            "issue_date": clean_str(item.get("issue_date"), 20),
            "credential_id": clean_str(item.get("credential_id"), 120),
            "link": clean_str(item.get("link"), 400),
        })

    links = {key: clean_str(data.get(key), 300) for key in ("linkedin", "github", "portfolio_url")}
    if not links["linkedin"]:
        match = re.search(r"linkedin\.com/[^\s)>\]]+", text, re.I)
        links["linkedin"] = f"https://{match.group(0)}" if match else None
    if not links["github"]:
        match = re.search(r"github\.com/[^\s)>\]]+", text, re.I)
        links["github"] = f"https://{match.group(0)}" if match else None

    level = clean_str(data.get("experience_level"), 30)
    if level not in ("fresher", "experienced"):
        level = "experienced" if experiences else "fresher"

    result = ExtractedResume(
        full_name=clean_str(data.get("full_name"), 200),
        email=email,
        phone=phone,
        location=clean_str(data.get("location"), 200),
        linkedin=links["linkedin"],
        github=links["github"],
        portfolio_url=links["portfolio_url"],
        headline=clean_str(data.get("headline"), 250),
        summary=clean_str(data.get("summary"), 3000),
        career_objective=clean_str(data.get("career_objective"), 2000),
        technical_skills=verified_skills,
        soft_skills=dedupe([clean_str(s, 60) or "" for s in (data.get("soft_skills") or [])], lowercase=True),
        education=education,
        experiences=experiences,
        projects=projects,
        certifications=certifications,
        achievements=dedupe([clean_str(a, 300) or "" for a in (data.get("achievements") or [])]),
        workshops_presentations=dedupe([clean_str(a, 300) or "" for a in (data.get("workshops_presentations") or [])]),
        extracurricular=dedupe([clean_str(a, 300) or "" for a in (data.get("extracurricular") or [])]),
        target_roles=dedupe([clean_str(r, 120) or "" for r in (data.get("target_roles") or [])]),
        experience_level=level,
        confidence=compute_confidence(data, education, experiences, projects, verified_skills),
    )
    return result


def compute_confidence(raw: Dict[str, Any], education, experiences, projects, skills) -> float:
    checks = [
        bool(clean_str(raw.get("full_name"))),
        bool(clean_str(raw.get("email"))),
        bool(skills),
        bool(education),
        bool(experiences) or bool(projects),
        bool(clean_str(raw.get("summary")) or clean_str(raw.get("headline"))),
    ]
    base = sum(1 for c in checks if c) / len(checks)
    if raw.get("confidence") is not None:
        try:
            model_conf = max(0.0, min(1.0, float(raw["confidence"])))
            return round(min(base, max(model_conf, base * 0.8)), 2)
        except (TypeError, ValueError):
            pass
    return round(base, 2)


def split_skills(value: str) -> List[str]:
    return dedupe([p.strip() for p in SKILL_SPLIT_RE.split(value or "") if p and p.strip()], lowercase=True)
