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


STOPWORDS = {"the", "and", "for", "with", "using", "based", "system", "systems", "app",
             "application", "project", "projects", "platform", "tool", "built", "from"}

# Common equivalences so a model that expands an abbreviation is not flagged.
SKILL_ALIASES = {
    "llm": "large language models", "llms": "large language models",
    "large language model": "large language models",
    "nlp": "natural language processing", "ml": "machine learning",
    "dl": "deep learning", "cv": "computer vision",
    "rag": "retrieval augmented generation", "genai": "generative ai",
    "gen ai": "generative ai", "js": "javascript", "ts": "typescript",
    "postgres": "postgresql", "k8s": "kubernetes", "db": "database",
}


def _norm(text: str) -> str:
    text = (text or "").lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9+#. ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _canon_skill(skill: str) -> str:
    key = _norm(skill)
    key = SKILL_ALIASES.get(key, key)
    return re.sub(r"\s+", " ", key).strip()


def _tokens(text: str) -> set[str]:
    return {w for w in _norm(text).split() if len(w) > 2 and w not in STOPWORDS}


def _skill_supported(skill: str, profile_keys: set[str], profile_text: str) -> bool:
    key = _canon_skill(skill)
    if not key:
        return True
    if key in profile_keys:
        return True
    if len(key) >= 3 and any(key == s or key in s or (len(s) >= 3 and s in key) for s in profile_keys):
        return True
    return len(key) >= 3 and key in profile_text


def _match_project(name, technologies, bullets, profile_projects):
    """Map a generated project back to a real one, or return None.

    Models routinely rename a project ("RAG-Based Question Answering System" for
    "Nexora AI"). Deleting that content loses real work, so score the overlap and
    restore the canonical name instead.
    """
    gen_tokens = _tokens(name or "")
    gen_tech = {_norm(t) for t in (technologies or []) if _norm(t)}
    gen_text = _tokens(" ".join(bullets or []))
    best_name, best_score = None, 0.0

    for project in profile_projects:
        p_tokens = _tokens(project.name or "")
        p_tech = {_norm(t) for t in (project.technologies or []) if _norm(t)}
        p_text = _tokens(" ".join([project.description or "", *(project.highlights or [])]))

        tech_overlap = len(gen_tech & p_tech)
        name_shared = len(gen_tokens & p_tokens)
        text_shared = len(gen_text & p_text)
        jaccard = name_shared / max(len(gen_tokens | p_tokens), 1)
        score = tech_overlap * 2 + name_shared + text_shared * 0.5 + jaccard

        matched = (tech_overlap >= 1
                   or (name_shared >= 1 and text_shared >= 2)
                   or jaccard >= 0.5)
        if matched and score > best_score:
            best_name, best_score = project.name, score
    return best_name


def _date_range(start: str | None, end: str | None, is_current: bool = False) -> str:
    left = (start or "").strip()
    right = "Present" if is_current else (end or "").strip()
    return " – ".join(part for part in (left, right) if part)


def _find_profile_experience(company: str, title: str, experiences):
    company_key, title_key = _norm(company), _norm(title)
    candidates = [item for item in experiences if _norm(item.company) == company_key and company_key]
    for item in candidates:
        if _norm(item.title) == title_key and title_key:
            return item
    # A title can be lightly rewritten; accept only a strong token overlap for the same employer.
    generated_tokens = _tokens(title_key)
    best, best_ratio = None, 0.0
    for item in candidates:
        source_tokens = _tokens(item.title or "")
        ratio = len(generated_tokens & source_tokens) / max(len(generated_tokens | source_tokens), 1)
        if ratio > best_ratio:
            best, best_ratio = item, ratio
    return best if best_ratio >= 0.6 else None


def verify_resume_content(content: Dict[str, Any], profile) -> Tuple[Dict[str, Any], List[str]]:
    """Restore canonical profile facts and discard unsupported generated claims."""
    issues: List[str] = []
    allowed_numbers = _numbers(profile_fact_text(profile))
    technical_profile = list(profile.technical_skills or [])
    soft_profile = list(profile.soft_skills or [])
    technical_keys = {_canon_skill(s) for s in technical_profile}
    soft_keys = {_canon_skill(s) for s in soft_profile}
    profile_text = _norm(profile_fact_text(profile))
    profile_experiences = list(profile.experiences or [])
    profile_projects = [p for p in (profile.projects or []) if p.name]

    def clean_claim(text: str, context: str) -> str:
        text = str(text or "").strip()
        unsupported = {n for n in _numbers(text) if n not in allowed_numbers}
        if unsupported:
            figures = ", ".join(f"{n:g}" for n in sorted(unsupported))
            issues.append(f"Dropped {context} because it contains unsupported figure(s) {figures}.")
            return ""
        return text

    def clean_bullets(bullets: List[str], context: str) -> List[str]:
        kept = []
        for bullet in bullets or []:
            text = clean_claim(str(bullet), context)
            if text:
                kept.append(text)
        return kept

    # The profile is the authoritative source for all contact details.
    content["personal_information"] = {
        "full_name": profile.full_name or "",
        "email": profile.email,
        "phone": profile.phone,
        "location": profile.location,
        "linkedin": profile.linkedin,
        "github": profile.github,
        "portfolio": profile.portfolio_url,
    }
    content["headline"] = profile.headline or (
        (profile.target_roles or [""])[0] if profile.target_roles else ""
    )
    content["summary"] = clean_claim(content.get("summary") or profile.summary or "", "the summary")
    content["objective"] = clean_claim(content.get("objective") or getattr(profile, "career_objective", None) or "", "the career objective") or None

    # Skill lists are constrained by their matching profile category.
    def clean_skills(items, allowed_keys, label):
        result = []
        for raw in items or []:
            skill = str(raw).strip()
            if not skill:
                continue
            if _canon_skill(skill) not in allowed_keys and not _skill_supported(skill, allowed_keys, profile_text):
                issues.append(f"Removed an unverified {label} skill: {skill}")
                continue
            result.append(skill)
        # Return the candidate's original spelling instead of an AI-expanded alias.
        canonical_lookup = {_canon_skill(s): s for s in (technical_profile if label == "technical" else soft_profile)}
        return [canonical_lookup.get(_canon_skill(s), s) for s in result]

    tech = clean_skills(content.get("technical_skills") or content.get("skills") or [],
                        technical_keys, "technical")
    soft = clean_skills(content.get("soft_skills") or [], soft_keys, "soft")
    content["technical_skills"] = tech
    content["soft_skills"] = soft
    content["skills"] = tech  # compatibility for v3 renderers and API consumers

    # Employers, titles, employment types and dates must map to a real profile record.
    verified_experience = []
    for role in content.get("experience", []) or []:
        bullets = clean_bullets(role.get("bullets"), f"role '{role.get('title', '')}'")
        source = _find_profile_experience(role.get("company", ""), role.get("title", ""), profile_experiences)
        if source is None:
            issues.append(
                f"Removed an experience entry that could not be matched to the profile: "
                f"{role.get('title') or 'role'} at {role.get('company') or 'an unnamed employer'}")
            continue
        if not bullets:
            # Existing source highlights may be used when the model returned no usable bullets.
            bullets = clean_bullets(list(source.highlights or []), f"role '{source.title}'")
        if not bullets:
            continue
        kind = (getattr(source, "kind", None) or "work").strip().lower().replace("_", " ").replace("-", " ")
        kind_labels = {
            "work": "Full-time",
            "internship": "Internship",
            "paid internship": "Paid Internship",
            "unpaid internship": "Unpaid Internship",
            "ppo internship": "PPO Internship",
            "training": "Training",
            "project based": "Project-Based Experience",
        }
        verified_experience.append({
            "company": source.company,
            "title": source.title,
            "employment_type": kind_labels.get(kind, kind.title()),
            "dates": _date_range(getattr(source, "start_date", None),
                                 getattr(source, "end_date", None),
                                 bool(getattr(source, "is_current", False))),
            "bullets": bullets,
        })
    content["experience"] = verified_experience

    # Projects must map to an actual project; restore canonical metadata and links.
    verified_projects = []
    for project in content.get("projects", []) or []:
        bullets = clean_bullets(project.get("bullets"), f"project '{project.get('name', '')}'")
        canonical = _match_project(project.get("name"), project.get("technologies"), bullets, profile_projects)
        source = next((p for p in profile_projects if p.name == canonical), None) if canonical else None
        if source is None:
            issues.append(f"Removed a project not present in the profile: {project.get('name', '')}")
            continue
        if _norm(source.name) != _norm(project.get("name")):
            issues.append(f"Restored the project's real name: '{project.get('name')}' -> '{source.name}'")
        if not bullets:
            bullets = clean_bullets(list(source.highlights or []), f"project '{source.name}'")
        if not bullets:
            continue
        verified_projects.append({
            "name": source.name,
            "description": source.description,
            "role": getattr(source, "role", None),
            "duration": _date_range(getattr(source, "start_date", None),
                                    getattr(source, "end_date", None)),
            "technologies": list(source.technologies or []),
            "link": source.link,
            "bullets": bullets,
        })
    content["projects"] = verified_projects

    # Restore education from source data so the model cannot alter degrees, grades or dates.
    known_institutions = {_norm(e.institution) for e in (profile.education or []) if e.institution}
    for entry in content.get("education") or []:
        institution = _norm(entry.get("institution"))
        if institution and not any(institution == k or institution in k or k in institution
                                   for k in known_institutions if k):
            issues.append(f"Removed education not present in the profile: {entry.get('institution')}")
    verified_education = []
    for source in (profile.education or []):
        verified_education.append({
            "institution": source.institution,
            "degree": " ".join(x for x in (source.degree, source.field_of_study) if x),
            "dates": _date_range(source.start_date, source.end_date),
            "grade": getattr(source, "grade", None),
        })
    def education_rank(item):
        degree = (item.get("degree") or "").lower()
        levels = (
            (7, ("phd", "ph.d", "doctorate", "doctoral")),
            (6, ("m.tech", "mtech", "m.e", "master", "mba", "m.sc", "msc", "mca", "postgraduate")),
            (5, ("b.tech", "btech", "b.e", "bachelor", "b.sc", "bsc", "bca", "bba", "undergraduate")),
            (4, ("diploma", "polytechnic", "associate")),
            (3, ("12th", "higher secondary", "intermediate", "senior secondary", "class xii")),
            (2, ("10th", "secondary", "ssc", "class x")),
        )
        for rank, markers in levels:
            if any(marker in degree for marker in markers):
                return rank
        return 1

    def education_year(item):
        years = re.findall(r"(?:19|20)\d{2}", str(item.get("dates") or ""))
        return int(years[-1]) if years else 0

    content["education"] = sorted(
        verified_education, key=lambda item: (education_rank(item), education_year(item)), reverse=True
    )

    # Keep credential wording exactly as entered by the candidate, but say so when
    # the model proposed something the profile does not contain.
    profile_certs = [c.name for c in (profile.certifications or []) if c.name]
    proposed_certs = [str(c).strip() for c in (content.get("certifications") or []) if str(c).strip()]
    known = {_norm(c) for c in profile_certs}
    for cert in proposed_certs:
        if _norm(cert) not in known:
            issues.append(f"Removed a certification not present in the profile: {cert}")
    content["certifications"] = profile_certs
    content["achievements"] = clean_bullets(list(profile.achievements or []), "achievements")
    content["workshops_presentations"] = clean_bullets(
        list(getattr(profile, "workshops_presentations", None) or []), "workshops and presentations"
    )
    profile_extras = list(getattr(profile, "extracurricular", None) or [])
    known_extras = {_norm(item) for item in profile_extras}
    for item in content.get("extracurricular") or []:
        if _norm(item) and not any(_norm(item) == k or _norm(item) in k or k in _norm(item)
                                   for k in known_extras if k):
            issues.append(f"Removed an extracurricular entry not present in the profile: {item}")
    content["extracurricular"] = clean_bullets(profile_extras, "extracurricular activities")

    return content, issues


def verify_cover_letter(content: Dict[str, Any], profile, company: str, job_title: str) -> List[str]:
    issues: List[str] = []
    text = " ".join([content.get("greeting", ""), *[p for p in content.get("paragraphs") or []],
                     content.get("closing", "")])
    allowed_numbers = _numbers(profile_fact_text(profile))
    unsupported = {n for n in _numbers(text) if n not in allowed_numbers}
    if unsupported:
        figures = ", ".join(f"{n:g}" for n in sorted(unsupported))
        issues.append("The letter mentions figures that are not in your profile: " + figures)
    if company and company.lower() not in text.lower():
        issues.append("The letter does not name the company.")
    if job_title and job_title.split()[0].lower() not in text.lower():
        issues.append("The letter does not reference the job title.")
    return issues
