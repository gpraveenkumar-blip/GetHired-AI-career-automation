"""Job description parsing: deterministic keyword analysis + optional LLM pass."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.core.errors import AppError
from app.document_processing.extraction_normalizer import dedupe
from app.document_processing.resume_extractor import TECH_VOCAB
from app.prompts.job_analysis.prompts import get_job_analysis_prompt
from app.schemas.extraction import JOB_ANALYSIS_SCHEMA, JobAnalysis

REQUIREMENT_HEADINGS = re.compile(
    r"^(requirements?|qualifications?|must have|required skills|what you.ll need|who you are)\s*:?\s*$", re.I
)
RESPONSIBILITY_HEADINGS = re.compile(
    r"^(responsibilities|what you.ll do|duties|role|the role|about the role)\s*:?\s*$", re.I
)
BULLET_RE = re.compile(r"^\s*[•\-\*\u2022]\s*")

SOFT_SKILLS = (
    "communication", "teamwork", "collaboration", "leadership", "problem solving",
    "problem-solving", "adaptability", "time management", "ownership", "mentoring",
    "stakeholder management", "presentation", "analytical thinking", "attention to detail",
    "critical thinking", "creativity", "interpersonal",
)
EDUCATION_RE = re.compile(
    r"b\.?tech|b\.?e\b|bachelor|master|m\.?tech|b\.?sc|m\.?sc|mba|degree|graduat|phd", re.I)
YEARS_RE = re.compile(r"\d+\s*\+?\s*(?:-\s*\d+\s*)?years?", re.I)
PREFERRED_RE = re.compile(r"preferred|nice to have|bonus|advantage|plus\b", re.I)
PREFERRED_HEADINGS = re.compile(
    r"^(preferred(?: qualifications)?|nice to have|good to have|bonus(?: points)?)\s*:?\s*$", re.I)

SENIORITY_HINTS = [
    ("intern", "intern"), ("fresher", "entry"), ("junior", "junior"), ("entry level", "entry"),
    ("mid-level", "mid"), ("senior", "senior"), ("staff", "staff"), ("principal", "principal"),
    ("lead", "lead"), ("manager", "manager"), ("director", "director"),
]


def extract_keywords(text: str, limit: int = 20) -> List[str]:
    lowered = text.lower()
    found = []
    for term in sorted(TECH_VOCAB):
        pattern = r"(?<![a-z0-9+#.])" + re.escape(term) + r"(?![a-z0-9+#])"
        if re.search(pattern, lowered):
            found.append(term)
    # Add frequent meaningful words from the posting as secondary keywords.
    words = re.findall(r"[A-Za-z][A-Za-z+#.\-]{2,}", text)
    stop = {"the", "and", "for", "with", "you", "will", "our", "are", "that", "this", "have",
            "from", "your", "who", "not", "but", "all", "can", "work", "team", "role", "job",
            "experience", "years", "ability", "strong", "including", "using", "well", "plus"}
    counts: Dict[str, int] = {}
    for word in words:
        key = word.lower()
        if key in stop or len(key) < 3:
            continue
        counts[key] = counts.get(key, 0) + 1
    frequent = [w for w, c in sorted(counts.items(), key=lambda kv: -kv[1]) if c >= 3]
    for word in frequent:
        if len(found) >= limit:
            break
        if word not in found:
            found.append(word)
    return found[:limit]


def _bullets_under(text: str, heading_re: re.Pattern) -> List[str]:
    lines = text.splitlines()
    collecting = False
    out: List[str] = []
    for line in lines:
        stripped = line.strip()
        if heading_re.match(stripped):
            collecting = True
            continue
        if collecting:
            if not stripped:
                if out:
                    break
                continue
            if len(stripped) < 60 and stripped.endswith(":") and not BULLET_RE.match(line):
                break
            out.append(BULLET_RE.sub("", stripped)[:300])
            if len(out) >= 8:
                break
    return out


def heuristic_job_analysis(text: str, title: Optional[str] = None,
                           company: Optional[str] = None) -> Dict[str, Any]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    keywords = extract_keywords(text)
    required = [k for k in keywords]
    responsibilities = _bullets_under(text, RESPONSIBILITY_HEADINGS)
    requirements = _bullets_under(text, REQUIREMENT_HEADINGS)

    seniority = None
    for hint, label in SENIORITY_HINTS:
        if re.search(rf"\b{re.escape(hint)}\b", f"{title or ''} {text[:800]}".lower()):
            seniority = label
            break
    years = re.search(r"(\d+)\s*\+?\s*(?:-\s*\d+\s*)?years?", text, re.I)
    experience_requirements = f"{years.group(0)} of experience" if years else ""

    summary = lines[0][:400] if lines else ""
    if title:
        summary = f"{title}" + (f" at {company}" if company else "") + (f" — {summary}" if summary and summary.lower() != title.lower() else "")

    preferred_lines = dedupe(_bullets_under(text, PREFERRED_HEADINGS)
                             + [line for line in requirements if PREFERRED_RE.search(line)])
    mandatory_lines = [line for line in requirements if not PREFERRED_RE.search(line)]

    preferred: List[str] = []
    for line in preferred_lines:
        preferred.extend([k for k in keywords if k in line.lower()])
    preferred = dedupe(preferred)
    required = [k for k in required if k not in preferred]

    technical = dedupe([k for k in keywords if k in TECH_VOCAB or any(k in t for t in TECH_VOCAB)])
    soft = dedupe([skill for skill in SOFT_SKILLS
                   if re.search(rf"(?<![a-z]){re.escape(skill)}(?![a-z])", text, re.I)])
    education_lines = dedupe([line for line in [*requirements, *responsibilities]
                              if EDUCATION_RE.search(line)])[:4]
    experience_lines = dedupe([line for line in requirements if YEARS_RE.search(line)])[:4]
    if not experience_lines and experience_requirements:
        experience_lines = [experience_requirements]

    return {
        "role_summary": summary[:600],
        "required_skills": required[:15],
        "preferred_skills": preferred[:10],
        "responsibilities": responsibilities[:8],
        "experience_requirements": experience_requirements,
        "keywords": keywords,
        "seniority": seniority,
        "education_requirements": education_lines[0] if education_lines else None,
        "mandatory_requirements": dedupe(mandatory_lines)[:8],
        "preferred_requirements": dedupe(preferred_lines)[:8],
        "technical_skills": technical[:15],
        "soft_skills": soft[:10],
        "education": education_lines,
        "experience": experience_lines,
    }


def detect_title_company(text: str) -> tuple[Optional[str], Optional[str]]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = None
    company = None
    for line in lines[:6]:
        if len(line) < 90 and re.search(r"engineer|developer|scientist|analyst|designer|manager|intern|architect", line, re.I):
            title = line[:250]
            break
    match = re.search(r"(?:at|@|company)\s*[:\-]?\s*([A-Z][\w&.\- ]{1,60})", "\n".join(lines[:12]))
    if match:
        company = match.group(1).strip()[:250]
    return title, company


class JobAnalyzer:
    """Produces a validated JobAnalysis. Falls back to deterministic parsing."""

    def __init__(self, router=None) -> None:
        self.router = router

    async def analyze(self, user_id: Optional[str], title: Optional[str], company: Optional[str],
                      description: str, use_llm: bool = True) -> tuple[JobAnalysis, Dict[str, Any]]:
        heuristic = heuristic_job_analysis(description, title, company)
        meta: Dict[str, Any] = {"method": "heuristic", "provider": None, "model": None}

        if use_llm and self.router is not None and user_id:
            prompt = get_job_analysis_prompt()
            try:
                from app.llm.interfaces import LLMRequest, Message

                result = await self.router.run(
                    user_id,
                    "job_analysis",
                    lambda model: LLMRequest(
                        messages=[Message(role="user", content=prompt.render(
                            job_title=title or "", company=company or "", description=description[:20000]))],
                        model=model, temperature=0.1, max_tokens=2000,
                    ).with_system(prompt.system),
                    schema=JOB_ANALYSIS_SCHEMA,
                )
                data = result.response.structured or {}
                merged = dict(heuristic)
                for key, value in data.items():
                    if value not in (None, "", [], {}):
                        merged[key] = value
                analysis = JobAnalysis.model_validate(merged)
                meta.update({"method": "hybrid", "provider": result.provider_key, "model": result.model})
                return analysis, meta
            except AppError as exc:
                meta["warning"] = f"AI analysis unavailable ({exc.code}); used deterministic analysis."
            except Exception:
                meta["warning"] = "AI analysis failed; used deterministic analysis."

        return JobAnalysis.model_validate(heuristic), meta
