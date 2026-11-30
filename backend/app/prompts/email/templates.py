"""The three email templates supplied in the course notes, kept verbatim.

Placeholders are written as [bracketed instructions]; `fill` replaces them with
real values, and anything left unresolved is replaced with a neutral phrase so
a delivered email never contains a bracket.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List

PLACEHOLDER_RE = re.compile(r"\[[^\]]+\]")


@dataclass(frozen=True)
class EmailTemplate:
    key: str
    label: str
    audience: str
    subject: str
    body: str


EXPERIENCED = EmailTemplate(
    key="experienced",
    label="Application — experienced candidate",
    audience="experienced",
    subject="Application for [Position Title] at [Company Name]",
    body="""Dear Hiring Manager,

I hope this email finds you well. I am writing to express my interest in the [Position Title] position at [Company Name], as advertised on [where you found the job posting, e.g., LinkedIn].

With a [mention number of years, e.g., five years] of experience in [relevant field or industry], I am confident in my ability to contribute effectively to your team and help [Company Name] achieve its goals.

Throughout my career, I have honed my skills in [mention relevant skills or experiences, e.g., project management, client relations, and data analysis], and I am eager to leverage this expertise to drive success in a dynamic and innovative environment like yours.

One aspect that particularly excites me about the opportunity at [Company Name] is [mention something specific about the company, such as its recent achievements, values, or projects]. I admire how [Company Name] is [mention something that aligns with your values or interests, such as its commitment to sustainability or its focus on cutting-edge technology], and I am eager to be a part of such a forward-thinking organization.

I have attached my resume for your review, which provides further detail about my background and accomplishments. I would welcome the opportunity to discuss how my skills and experiences align with the needs of your team in more detail.

Thank you for considering my application. I look forward to the possibility of contributing to the success of [Company Name].

Warm regards,""",
)

FRESHER = EmailTemplate(
    key="fresher",
    label="Application — fresher",
    audience="fresher",
    subject="Application for [Position Title] at [Company Name]",
    body="""Dear Hiring Manager,

I am writing to express my interest in the [Position Title] position at [Company Name], as advertised on [where you found the job posting, e.g., LinkedIn]. As a recent graduate with a [mention your degree and field of study, e.g., Bachelor's degree in Computer Science], I am eager to kick-start my career and contribute to a dynamic organization like yours.

I have acquired valuable skills and knowledge through my academic coursework, internships, and extracurricular activities. During my studies, I developed a strong foundation in [mention relevant skills or knowledge areas, e.g., programming languages, data analysis, or problem-solving], and I am excited to apply these skills in a real-world setting.

I am particularly drawn to the opportunity at [Company Name] because [mention something specific about the company, such as its innovative projects, company culture, or commitment to employee growth and development]. I am impressed by [Company Name]'s dedication to [mention something that aligns with your values or interests, such as sustainability or social responsibility], and I am eager to be a part of such a purpose-driven organization.

I am highly motivated, quick to learn, and adaptable to new environments. I am confident that my passion for [mention relevant field or industry, e.g., technology or marketing] and my eagerness to contribute will make me a valuable asset to your team.

I have enclosed my resume for your review, which provides additional details about my education, skills, and experiences. I would welcome the opportunity to discuss how I can contribute to the success of [Company Name] in more detail.

Thank you for considering my application. I am excited about the possibility of joining your team and contributing to the growth and success of [Company Name].

Sincerely,""",
)

FOLLOW_UP = EmailTemplate(
    key="follow_up",
    label="Interview follow-up",
    audience="post-interview",
    subject="Follow-Up: Interview for [Position Title] at [Company Name]",
    body="""Dear [Hiring Manager's Name],

I hope this email finds you well. I wanted to express my gratitude for the opportunity to interview for the [Position Title] position at [Company Name]. It was a pleasure speaking with you and learning more about the exciting work being done at your company.

I am writing to inquire about the status of the hiring process and to express my continued interest in joining your team. I am genuinely enthusiastic about the opportunity to contribute to [Company Name] and am eager to bring my skills and experiences to the role.

I am particularly drawn to [Company Name]'s [mention specific aspects of the company that excite you, such as its innovative projects, company culture, or mission statement]. I am confident that my background in [mention relevant skills or experiences] aligns well with the needs of the team, and I am eager to contribute to the success of [Company Name].

If there are any additional materials or information you require from me, please do not hesitate to ask. I am available at your convenience for any further discussions or interviews.

Thank you once again for considering my application. I look forward to the possibility of working together at [Company Name] and contributing to its continued success.

Warm regards,""",
)

TEMPLATES: Dict[str, EmailTemplate] = {t.key: t for t in (EXPERIENCED, FRESHER, FOLLOW_UP)}


def get_template(key: str) -> EmailTemplate:
    return TEMPLATES.get((key or "").strip().lower(), FRESHER)


def list_templates() -> List[dict]:
    return [{"key": t.key, "label": t.label, "audience": t.audience, "subject": t.subject}
            for t in TEMPLATES.values()]


def unresolved(text: str) -> List[str]:
    return PLACEHOLDER_RE.findall(text or "")


def fill(template: EmailTemplate, values: Dict[str, str]) -> tuple[str, str]:
    """Deterministic fill: replace known placeholders, drop the rest."""
    subject, body = template.subject, template.body
    for placeholder, value in values.items():
        subject = subject.replace(placeholder, value)
        body = body.replace(placeholder, value)
    subject = PLACEHOLDER_RE.sub(values.get("_fallback_title", "this role"), subject)
    body = PLACEHOLDER_RE.sub("", body)
    body = re.sub(r"[ \t]{2,}", " ", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return subject.strip(), body
