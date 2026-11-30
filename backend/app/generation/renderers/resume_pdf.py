"""Resume PDF renderer (ReportLab), driven by a ResumeTemplate."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.generation.renderers.templates import ResumeTemplate, get_template
from app.generation.renderers.text_utils import contact_line, links, xml_esc


def _styles(tpl: ResumeTemplate):
    accent = colors.HexColor(tpl.accent)
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle("Name", parent=base["Title"], fontName=tpl.bold_font,
                               fontSize=tpl.name_size, leading=tpl.name_size + 4,
                               alignment=TA_CENTER, spaceAfter=2),
        "contact": ParagraphStyle("Contact", parent=base["Normal"], fontSize=tpl.body_size - 0.6,
                                  leading=tpl.body_size + 1.5, alignment=TA_CENTER,
                                  textColor=colors.HexColor("#374151")),
        "headline": ParagraphStyle("Headline", parent=base["Normal"], fontSize=tpl.body_size + 0.8,
                                   leading=tpl.body_size + 3, alignment=TA_CENTER,
                                   textColor=accent, spaceBefore=2),
        "section": ParagraphStyle("Section", parent=base["Heading2"], fontName=tpl.bold_font,
                                  fontSize=tpl.heading_size, leading=tpl.heading_size + 2.5,
                                  textColor=accent, spaceBefore=tpl.heading_space_before,
                                  spaceAfter=3),
        "role": ParagraphStyle("Role", parent=base["Normal"], fontName=tpl.bold_font,
                               fontSize=tpl.body_size + 0.4, leading=tpl.body_size + 2.8,
                               spaceBefore=tpl.role_space_before),
        "dates": ParagraphStyle("Dates", parent=base["Normal"], fontSize=tpl.body_size - 0.8,
                                leading=tpl.body_size + 1.8, textColor=colors.HexColor("#4B5563")),
        "body": ParagraphStyle("Body", parent=base["Normal"], fontSize=tpl.body_size,
                               leading=tpl.body_size + 3),
        "bullet": ParagraphStyle("Bullet", parent=base["Normal"], fontSize=tpl.body_size,
                                 leading=tpl.body_size + 3),
    }


def _bullets(items, style):
    items = [i for i in (items or []) if i]
    if not items:
        return Spacer(1, 1)
    return ListFlowable(
        [ListItem(Paragraph(xml_esc(i), style), leftIndent=10) for i in items],
        bulletType="bullet", start="•", leftIndent=12, bulletFontSize=7, spaceBefore=1,
    )


def render_resume_pdf(profile, content: Dict[str, Any], output_path: Path,
                      template: Optional[ResumeTemplate] = None) -> Path:
    tpl = template or get_template(None)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles(tpl)
    accent = colors.HexColor(tpl.accent)
    doc = SimpleDocTemplate(
        str(output_path), pagesize=A4,
        leftMargin=tpl.margin_mm * mm, rightMargin=tpl.margin_mm * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"{profile.full_name or 'Resume'} — Resume", author=profile.full_name or "",
    )
    story = []
    story.append(Paragraph(xml_esc(profile.full_name or "Your Name"), styles["name"]))
    line = contact_line(profile)
    if line:
        story.append(Paragraph(xml_esc(line), styles["contact"]))
    link_line = " | ".join(links(profile)[:3])
    if link_line:
        story.append(Paragraph(xml_esc(link_line), styles["contact"]))
    if content.get("headline"):
        story.append(Paragraph(xml_esc(content["headline"]), styles["headline"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=0.8, color=accent, spaceAfter=2))

    def section(title: str) -> None:
        heading = title.upper() if tpl.uppercase_headings else title.title()
        story.append(Paragraph(heading, styles["section"]))
        if tpl.rule_under_heading:
            story.append(HRFlowable(width="100%", thickness=0.4,
                                    color=colors.HexColor("#D1D5DB"), spaceAfter=2))

    for name in tpl.section_order:
        if name == "objective" and content.get("objective"):
            section("Career Objective")
            story.append(Paragraph(xml_esc(content["objective"]), styles["body"]))

        elif name == "summary" and content.get("summary"):
            section("Professional Summary")
            story.append(Paragraph(xml_esc(content["summary"]), styles["body"]))

        elif name == "skills" and (content.get("technical_skills") or content.get("skills")):
            section("Technical Skills")
            skills = content.get("technical_skills") or content.get("skills") or []
            story.append(Paragraph(xml_esc(tpl.skills_separator.join(skills)), styles["body"]))

        elif name == "soft_skills" and content.get("soft_skills"):
            section("Soft Skills")
            story.append(Paragraph(xml_esc(tpl.skills_separator.join(content["soft_skills"])), styles["body"]))

        elif name == "experience" and content.get("experience"):
            section("Experience")
            for role in content["experience"]:
                title = xml_esc(role.get("title", ""))
                company = role.get("company", "")
                story.append(Paragraph(title + (f" — {xml_esc(company)}" if company else ""), styles["role"]))
                if role.get("employment_type"):
                    story.append(Paragraph(xml_esc(role["employment_type"]), styles["dates"]))
                if role.get("dates"):
                    story.append(Paragraph(xml_esc(role["dates"]), styles["dates"]))
                story.append(_bullets(role.get("bullets"), styles["bullet"]))

        elif name == "projects" and content.get("projects"):
            section("Projects")
            for project in content["projects"]:
                title = xml_esc(project.get("name", ""))
                tech = project.get("technologies") or []
                story.append(Paragraph(
                    title + (f" <font size=8 color='#4B5563'>| {xml_esc(', '.join(tech))}</font>" if tech else ""),
                    styles["role"]))
                project_meta = " | ".join(x for x in (project.get("role"), project.get("duration")) if x)
                if project_meta:
                    story.append(Paragraph(xml_esc(project_meta), styles["dates"]))
                if project.get("description"):
                    story.append(Paragraph(xml_esc(project["description"]), styles["body"]))
                if project.get("link"):
                    story.append(Paragraph(xml_esc(project["link"]), styles["dates"]))
                story.append(_bullets(project.get("bullets"), styles["bullet"]))

        elif name == "education" and content.get("education"):
            section("Education")
            for edu in content["education"]:
                degree = edu.get("degree") or ""
                story.append(Paragraph(
                    f"{xml_esc(degree)}" + (f" — {xml_esc(edu.get('institution', ''))}"
                                            if edu.get("institution") else ""),
                    styles["role"]))
                meta = " | ".join([x for x in (edu.get("dates"), edu.get("grade")) if x])
                if meta:
                    story.append(Paragraph(xml_esc(meta), styles["dates"]))

        elif name == "certifications" and content.get("certifications"):
            section("Certifications")
            story.append(_bullets(content["certifications"], styles["bullet"]))

        elif name == "achievements" and content.get("achievements"):
            section("Achievements")
            story.append(_bullets(content["achievements"], styles["bullet"]))

        elif name == "workshops_presentations" and content.get("workshops_presentations"):
            section("Workshops & Presentations")
            story.append(_bullets(content["workshops_presentations"], styles["bullet"]))

        elif name == "extracurricular" and content.get("extracurricular"):
            section("Extracurricular Activities")
            story.append(_bullets(content["extracurricular"], styles["bullet"]))

    doc.build(story)
    return output_path
