"""Resume extraction: deterministic parser first, LLM refinement second.

The deterministic parser always runs, so extraction still works with no AI
provider configured. When a provider is available, its structured output is
merged in and then re-validated by extraction_normalizer (no invented facts).
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.core.errors import AppError, ValidationError
from app.document_processing.extraction_normalizer import (
    EMAIL_RE,
    PHONE_RE,
    dedupe,
    normalize_extraction,
    split_skills,
)
from app.prompts.extraction.prompts import get_extraction_prompt
from app.schemas.extraction import ExtractedResume

logger = logging.getLogger("gethired.extraction")

SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "profile", "objective", "about me", "about"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack"],
    "education": ["education", "academics", "academic background", "qualifications"],
    "experience": ["experience", "work experience", "professional experience", "employment",
                   "employment history", "internships", "internship experience"],
    "projects": ["projects", "personal projects", "academic projects", "key projects"],
    "certifications": ["certifications", "certificates", "licenses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "activities"],
}

DATE_RANGE_RE = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4})"
    r"\s*(?:-|–|—|to)\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4}|present|current)",
    re.I,
)
BULLET_RE = re.compile(r"^\s*[•\-\*\u2022\u25cf\u25aa]\s*")


def _canonical_section(line: str) -> Optional[str]:
    cleaned = re.sub(r"[^a-z &]", "", line.strip().lower()).strip()
    if not cleaned or len(cleaned) > 40:
        return None
    for key, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return key
    return None


def split_sections(text: str) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {"header": []}
    current = "header"
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            continue
        candidate = _canonical_section(line)
        if candidate:
            current = candidate
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line.strip())
    return sections


def _first_line_name(lines: List[str]) -> Optional[str]:
    for line in lines[:6]:
        if EMAIL_RE.search(line) or PHONE_RE.search(line) or "http" in line.lower():
            continue
        if line.lower().startswith(("resume", "curriculum vitae", "cv")):
            continue
        words = line.split()
        if 1 < len(words) <= 5 and len(line) <= 60 and re.fullmatch(r"[A-Za-z.\s'\-]+", line):
            return line.strip()
    return None


def _parse_education(lines: List[str]) -> List[dict]:
    entries: List[dict] = []
    buffer: List[str] = []
    institution_re = r"university|college|institute|school|academy|iit|nit|bits|polytechnic"
    degree_re = (r"b\.?tech|m\.?tech|b\.?e\b|m\.?e\b|bachelor|master|phd|b\.?sc|m\.?sc|mba|bca|mca|"
                 r"diploma|intermediate|12th|10th")

    def flush() -> None:
        if not buffer:
            return
        block = [b for b in buffer if b.strip()]
        segments: List[str] = []
        for line in block:
            segments.extend([seg.strip(" ,;") for seg in re.split(r"\s*\|\s*|\s{2,}", line) if seg.strip()])
        institution = next((s for s in segments if re.search(institution_re, s, re.I)), None)
        degree = next((s for s in segments if re.search(degree_re, s, re.I)), None)
        if institution is None:
            institution = segments[1] if len(segments) > 1 else (segments[0] if segments else "")
        if degree is None and segments and segments[0] != institution:
            degree = segments[0]
        dates = DATE_RANGE_RE.search(" ".join(block))
        grade = next((s for s in segments if re.search(r"cgpa|gpa|percentage|%", s, re.I)), None)
        entries.append({
            "institution": re.sub(r"\s{2,}", " ", institution)[:250],
            "degree": degree[:200] if degree else None,
            "field_of_study": None,
            "start_date": dates.group(1) if dates else None,
            "end_date": dates.group(2) if dates else None,
            "grade": grade[:50] if grade else None,
            "location": None,
            "details": None,
        })
        buffer.clear()

    for line in lines:
        if BULLET_RE.match(line):
            continue
        has_dates = bool(DATE_RANGE_RE.search(line))
        starts_entry = has_dates or re.search(institution_re, line, re.I)
        if starts_entry and buffer:
            flush()
        buffer.append(BULLET_RE.sub("", line).strip())
    flush()
    return entries[:6]


def _parse_experience(lines: List[str]) -> List[dict]:
    entries: List[dict] = []
    current: Optional[dict] = None

    def flush() -> None:
        nonlocal current
        if current and (current["company"] or current["title"]):
            entries.append(current)
        current = None

    for line in lines:
        stripped = BULLET_RE.sub("", line).strip()
        is_bullet = bool(BULLET_RE.match(line)) or line.strip().startswith("-")
        dates = DATE_RANGE_RE.search(stripped)
        if is_bullet and current:
            current["highlights"].append(stripped[:400])
            continue
        if dates and len(stripped) < 160:
            flush()
            header = DATE_RANGE_RE.sub("", stripped).strip(" |,-–—")
            parts = [p.strip() for p in re.split(r"\s+[|@]\s+|,\s+(?=[A-Z])|\s+at\s+", header) if p.strip()]
            title = parts[0] if parts else ""
            company = parts[1] if len(parts) > 1 else ""
            if company and re.search(r"engineer|developer|intern|analyst|scientist|manager|consultant", title, re.I) is None:
                title, company = company, title
            current = {
                "kind": "internship" if re.search(r"intern", header, re.I) else "work",
                "company": company[:250], "title": title[:250], "location": None,
                "start_date": dates.group(1), "end_date": dates.group(2),
                "is_current": bool(re.search(r"present|current", dates.group(2), re.I)),
                "description": None, "highlights": [], "technologies": [],
            }
            continue
        if current is None and len(stripped) < 140:
            parts = [p.strip() for p in re.split(r"\s+[|@]\s+|\s+at\s+", stripped) if p.strip()]
            if len(parts) >= 2:
                current = {
                    "kind": "internship" if re.search(r"intern", stripped, re.I) else "work",
                    "company": parts[1][:250], "title": parts[0][:250], "location": None,
                    "start_date": None, "end_date": None, "is_current": False,
                    "description": None, "highlights": [], "technologies": [],
                }
                continue
        if current and len(stripped) > 20:
            current["highlights"].append(stripped[:400])
    flush()
    return entries[:10]


def _parse_projects(lines: List[str]) -> List[dict]:
    projects: List[dict] = []
    current: Optional[dict] = None
    for line in lines:
        is_bullet = bool(BULLET_RE.match(line))
        stripped = BULLET_RE.sub("", line).strip()
        if not stripped:
            continue
        if is_bullet and current:
            current["highlights"].append(stripped[:400])
            continue
        tech_match = re.search(r"(?:tech(?:nologies)?|stack|built with)\s*[:\-]\s*(.+)", stripped, re.I)
        if tech_match and current:
            current["technologies"] = split_skills(tech_match.group(1))
            continue
        if len(stripped) < 120:
            if current:
                projects.append(current)
            name = re.split(r"\s*[:\-–]\s*", stripped)[0].strip()
            current = {"name": name[:250], "description": None, "highlights": [],
                       "technologies": [], "link": None, "start_date": None, "end_date": None}
        elif current:
            current["highlights"].append(stripped[:400])
    if current:
        projects.append(current)
    for project in projects:
        if not project["technologies"]:
            joined = " ".join(project["highlights"])
            project["technologies"] = _match_tech_vocab(joined)[:8]
    return projects[:10]


TECH_VOCAB = {
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust", "kotlin", "swift",
    "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "sqlite", "oracle",
    "react", "next.js", "vue", "angular", "svelte", "node.js", "express", "fastapi", "django",
    "flask", "spring", "rails", "graphql", "rest", "grpc", "docker", "kubernetes", "terraform",
    "aws", "azure", "gcp", "linux", "git", "github actions", "jenkins", "ci/cd",
    "pytorch", "tensorflow", "keras", "scikit-learn", "pandas", "numpy", "matplotlib",
    "opencv", "hugging face", "transformers", "langchain", "llamaindex", "rag", "llm",
    "openai", "gemini", "anthropic", "prompt engineering", "fine-tuning", "mlops",
    "airflow", "spark", "kafka", "hadoop", "dbt", "snowflake", "databricks",
    "html", "css", "tailwind", "figma", "jest", "pytest", "selenium", "cypress",
    "celery", "rabbitmq", "nginx", "microservices", "system design", "agile", "scrum",
}


def _match_tech_vocab(text: str) -> List[str]:
    lowered = text.lower()
    found = []
    for term in sorted(TECH_VOCAB):
        pattern = r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#])"
        if re.search(pattern, lowered):
            found.append(term)
    return found


def heuristic_extract(text: str) -> Dict[str, Any]:
    """Deterministic extraction. Runs with no AI provider at all."""
    sections = split_sections(text)
    header = sections.get("header", [])
    header_text = "\n".join(header[:12])
    email_match = EMAIL_RE.search(text)
    phone_match = PHONE_RE.search(header_text) or PHONE_RE.search(text[:400])
    linkedin = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/[^\s)>\]]+", text, re.I)
    github = re.search(r"(?:https?://)?(?:www\.)?github\.com/[^\s)>\]]+", text, re.I)
    portfolio = next(
        (m.group(0) for m in re.finditer(r"https?://[^\s)>\]]+", text)
         if not re.search(r"linkedin|github|mailto", m.group(0), re.I)),
        None,
    )

    skills: List[str] = []
    for line in sections.get("skills", []):
        skills.extend(split_skills(BULLET_RE.sub("", line)))
    if not skills:
        skills = _match_tech_vocab(text)

    summary = " ".join(sections.get("summary", []))[:2000] or None
    headline = None
    for line in header[1:5]:
        if re.search(r"engineer|developer|scientist|analyst|designer|manager|intern", line, re.I):
            headline = line[:250]
            break

    education = _parse_education(sections.get("education", []))
    experiences = _parse_experience(sections.get("experience", []))
    projects = _parse_projects(sections.get("projects", []))
    certifications = []
    for line in sections.get("certifications", []):
        name = BULLET_RE.sub("", line).strip()
        if name and len(name) < 200:
            parts = re.split(r"\s+[|–-]\s+", name)
            certifications.append({"name": parts[0][:250], "issuer": parts[1][:250] if len(parts) > 1 else None})
    achievements = [BULLET_RE.sub("", line).strip()[:300] for line in sections.get("achievements", []) if line.strip()]

    return {
        "full_name": _first_line_name(header) or _first_line_name(text.splitlines()),
        "email": email_match.group(0) if email_match else None,
        "phone": phone_match.group(0).strip() if phone_match else None,
        "location": None,
        "linkedin": ("https://" + linkedin.group(0).replace("https://", "")) if linkedin else None,
        "github": ("https://" + github.group(0).replace("https://", "")) if github else None,
        "portfolio_url": portfolio,
        "headline": headline,
        "summary": summary,
        "technical_skills": dedupe(skills, lowercase=True)[:60],
        "soft_skills": [],
        "education": education,
        "experiences": experiences,
        "projects": projects,
        "certifications": certifications,
        "achievements": achievements,
        "target_roles": [],
        "experience_level": "experienced" if experiences else "fresher",
    }


def _merge(heuristic: Dict[str, Any], llm: Dict[str, Any]) -> Dict[str, Any]:
    """LLM values win where present; heuristic fills gaps. Nothing is invented."""
    merged = dict(heuristic)
    for key, value in (llm or {}).items():
        if value in (None, "", [], {}):
            continue
        if isinstance(value, list) and isinstance(merged.get(key), list):
            merged[key] = dedupe([*value, *merged[key]], lowercase=key in ("technical_skills", "soft_skills"))
        elif isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


class ResumeExtractor:
    def __init__(self, router=None) -> None:
        self.router = router

    async def extract(self, text: str, user_id: Optional[str] = None,
                      use_llm: bool = True) -> Tuple[ExtractedResume, Dict[str, Any]]:
        heuristic = heuristic_extract(text)
        meta: Dict[str, Any] = {"method": "heuristic", "provider": None, "model": None, "warning": None}

        if use_llm and self.router is not None and user_id:
            prompt = get_extraction_prompt()
            try:
                from app.llm.interfaces import LLMRequest, Message

                result = await self.router.run(
                    user_id,
                    "extraction",
                    lambda model: LLMRequest(
                        messages=[Message(role="user", content=prompt.render(text=text[:24000]))],
                        model=model, temperature=0.0, max_tokens=4000,
                    ).with_system(prompt.system),
                    schema=prompt.output_schema,
                )
                llm_data = result.response.structured or {}
                merged = _merge(heuristic, llm_data)
                meta.update({"method": "hybrid", "provider": result.provider_key, "model": result.model})
                normalized = normalize_extraction(merged, text)
                return normalized, meta
            except AppError as exc:
                meta["warning"] = f"AI extraction unavailable ({exc.code}); used the deterministic parser."
                logger.info("LLM extraction failed: %s", exc.code)
            except Exception as exc:  # never lose the deterministic result
                meta["warning"] = "AI extraction failed; used the deterministic parser."
                logger.warning("LLM extraction error: %s", exc.__class__.__name__)

        return normalize_extraction(heuristic, text), meta


def extraction_to_profile_payload(extracted: ExtractedResume) -> Dict[str, Any]:
    data = extracted.model_dump()
    data.pop("confidence", None)
    return data
