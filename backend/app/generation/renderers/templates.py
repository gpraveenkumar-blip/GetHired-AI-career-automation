"""Resume templates: the single source of layout truth.

A template owns colours, sizes, margins, section order and separators. Both the
PDF and DOCX renderers read from it, so the two exports can never drift apart,
and the same content always produces the same document.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

SECTIONS = ("objective", "summary", "skills", "soft_skills", "experience", "projects", "education",
            "certifications", "achievements", "workshops_presentations", "extracurricular")


@dataclass(frozen=True)
class ResumeTemplate:
    key: str
    label: str
    description: str
    accent: str = "#1D4ED8"
    font: str = "Helvetica"
    bold_font: str = "Helvetica-Bold"
    name_size: int = 19
    heading_size: float = 10.5
    body_size: float = 9.2
    margin_mm: float = 16
    section_order: tuple = SECTIONS
    uppercase_headings: bool = True
    rule_under_heading: bool = True
    skills_separator: str = " • "
    heading_space_before: int = 9
    role_space_before: int = 4

    def as_dict(self) -> Dict[str, object]:
        return {"key": self.key, "label": self.label, "description": self.description}


CLASSIC = ResumeTemplate(
    key="classic", label="Classic",
    description="Single column, blue accents, ATS-friendly. The default.",
)

COMPACT = ResumeTemplate(
    key="compact", label="Compact",
    description="Tighter margins and smaller type — fits more content on one page.",
    accent="#0F766E", font="Helvetica", name_size=17, heading_size=9.6,
    body_size=8.7, margin_mm=12, skills_separator=" · ",
    heading_space_before=6, role_space_before=2,
)

MODERN = ResumeTemplate(
    key="modern", label="Modern",
    description="Indigo accents, experience first, wider spacing.",
    accent="#4F46E5", name_size=21, heading_size=11, body_size=9.4,
    margin_mm=18,
    section_order=("objective", "summary", "experience", "projects", "skills", "soft_skills", "education",
                   "certifications", "achievements", "workshops_presentations", "extracurricular"),
    heading_space_before=11,
)

ACADEMIC = ResumeTemplate(
    key="academic", label="Academic",
    description="Education first — for freshers and campus placements.",
    accent="#1E3A8A", name_size=18, heading_size=10, body_size=9.0, margin_mm=15,
    section_order=("objective", "summary", "education", "skills", "soft_skills", "projects", "experience",
                   "certifications", "achievements", "workshops_presentations", "extracurricular"),
)

TECHNICAL = ResumeTemplate(
    key="technical", label="Technical",
    description="Skills block right under the summary; dense, keyword-forward.",
    accent="#0B7285", name_size=19, heading_size=9.8, body_size=8.6, margin_mm=13,
    heading_space_before=5, role_space_before=2,
    section_order=("objective", "summary", "skills", "soft_skills", "projects", "experience", "education",
                   "certifications", "achievements", "workshops_presentations", "extracurricular"),
)

ELEGANT = ResumeTemplate(
    key="elegant", label="Elegant",
    description="Serif type, wider margins, quieter rules.",
    accent="#111827", font="Times-Roman", bold_font="Times-Bold",
    name_size=21, heading_size=10.6, body_size=9.4, margin_mm=19,
    rule_under_heading=False,
)

TEMPLATES: Dict[str, ResumeTemplate] = {
    t.key: t for t in (CLASSIC, COMPACT, MODERN, ACADEMIC, TECHNICAL, ELEGANT)
}
DEFAULT_TEMPLATE_KEY = "classic"


def get_template(key: Optional[str]) -> ResumeTemplate:
    """Unknown or missing keys fall back to classic rather than failing a request."""
    return TEMPLATES.get((key or "").strip().lower(), TEMPLATES[DEFAULT_TEMPLATE_KEY])


def list_templates() -> List[Dict[str, object]]:
    return [t.as_dict() for t in TEMPLATES.values()]
