"""Post-generation fact guard.

Deterministic validation that runs on every generated asset:
  * numeric claims must already exist in the profile,
  * skills must come from the profile,
  * employers/projects must come from the profile.
Anything unsupported is removed and reported, never silently kept.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

from app.generation.context import profile_fact_text

NUMBER_RE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(%|percent|k\b|m\b|bn\b|billion|million)?", re.I)
MULTIPLIERS = {"k": 1_000, "m": 1_000_000, "million": 1_000_000,
               "bn": 1_000_000_000, "billion": 1_000_000_000}
COMPANY_SPLIT = re.compile(r"\s+(?:at|@)\s+", re.I)


def _numbers(text: str) -> set[float]:
    """Every figure in the text as a comparable value.

    "10k" and "10,000" normalise to the same number, so a model that reformats
    a real metric is not flagged as a fabrication.
    """
    values: set[float] = set()
    for match in NUMBER_RE.finditer(text or ""):
        raw = match.group(1).replace(",", "")
        suffix = (match.group(2) or "").lower()
        try:
            base = float(raw)
        except ValueError:
            continue
        values.add(round(base, 4))
        multiplier = MULTIPLIERS.get(suffix)
        if multiplier:
            values.add(round(base * multiplier, 4))
    return values


def verify_resume_content(content: Dict[str, Any], profile) -> Tuple[Dict[str, Any], List[str]]:
    issues: List[str] = []
    allowed_numbers = _numbers(profile_fact_text(profile))
    profile_skills = {s.lower() for s in (profile.technical_skills or [])}
    profile_skills |= {s.lower() for s in (profile.soft_skills or [])}
    profile_companies = {(x.company or "").lower() for x in (profile.experiences or []) if x.company}
    profile_projects = {(p.name or "").lower() for p in (profile.projects or []) if p.name}

    def clean_bullets(bullets: List[str], context: str) -> List[str]:
        kept = []
        for bullet in bullets or []:
            text = str(bullet).strip()
            if not text:
                continue
            unsupported = {n for n in _numbers(text) if n not in allowed_numbers}
            if unsupported:
                figures = ", ".join(f"{n:g}" for n in sorted(unsupported))
                issues.append(
                    f"Dropped a claim in {context} — the figure(s) {figures} are not in your profile: {text[:90]}"
                )
                continue
            kept.append(text)
        return kept

    for role in content.get("experience", []) or []:
        role["bullets"] = clean_bullets(role.get("bullets"), f"role '{role.get('title', '')}'")
        company = (role.get("company") or "").lower()
        if company and profile_companies and company not in profile_companies:
            if not any(company in c or c in company for c in profile_companies if c):
                issues.append(f"Removed a role at an employer not present in the profile: {role.get('company')}")
                role["company"] = ""
                role["bullets"] = []

    for project in content.get("projects", []) or []:
        project["bullets"] = clean_bullets(project.get("bullets"), f"project '{project.get('name', '')}'")
        name = (project.get("name") or "").lower()
        if profile_projects and name and not any(name == p or name in p or p in name for p in profile_projects):
            issues.append(f"Removed a project not present in the profile: {project.get('name')}")
            project["bullets"] = []
            project["name"] = ""

    cleaned_skills = []
    for skill in content.get("skills", []) or []:
        key = str(skill).strip().lower()
        if not key:
            continue
        if profile_skills and not any(key == s or key in s or s in key for s in profile_skills):
            issues.append(f"Removed a skill not present in the profile: {skill}")
            continue
        cleaned_skills.append(str(skill).strip())
    content["skills"] = cleaned_skills

    content["experience"] = [r for r in (content.get("experience") or []) if r.get("bullets")]
    content["projects"] = [p for p in (content.get("projects") or []) if p.get("bullets")]
    content["achievements"] = clean_bullets(content.get("achievements") or [], "achievements")
    return content, issues


def verify_cover_letter(content: Dict[str, Any], profile, company: str, job_title: str) -> List[str]:
    issues: List[str] = []
    text = " ".join([content.get("greeting", ""), *[p for p in content.get("paragraphs") or []],
                     content.get("closing", "")])
    allowed_numbers = _numbers(profile_fact_text(profile))
    unsupported = {n for n in _numbers(text) if n not in allowed_numbers}
    if unsupported:
        issues.append("The letter contains numbers that are not in the profile: " + ", ".join(sorted(unsupported)))
    if company and company.lower() not in text.lower():
        issues.append("The letter does not name the company.")
    if job_title and job_title.split()[0].lower() not in text.lower():
        issues.append("The letter does not reference the job title.")
    return issues
