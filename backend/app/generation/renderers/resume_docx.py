"""Resume DOCX renderer (python-docx), driven by the same ResumeTemplate as the PDF."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm, Pt, RGBColor

from app.generation.renderers.templates import ResumeTemplate, get_template
from app.generation.renderers.text_utils import contact_line, links

GREY = RGBColor(0x4B, 0x55, 0x63)


def _accent(tpl: ResumeTemplate) -> RGBColor:
    value = tpl.accent.lstrip("#")
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def render_resume_docx(profile, content: Dict[str, Any], output_path: Path,
                       template: Optional[ResumeTemplate] = None) -> Path:
    tpl = template or get_template(None)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    accent = _accent(tpl)
    doc = Document()
    for section in doc.sections:
        section.left_margin = Mm(tpl.margin_mm)
        section.right_margin = Mm(tpl.margin_mm)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(tpl.body_size)

    def section_heading(title: str) -> None:
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.space_before = Pt(tpl.heading_space_before)
        paragraph.paragraph_format.space_after = Pt(2)
        run = paragraph.add_run(title.upper() if tpl.uppercase_headings else title.title())
        run.bold = True
        run.font.size = Pt(tpl.heading_size)
        run.font.color.rgb = accent

    def bullet(text: str) -> None:
        paragraph = doc.add_paragraph(text, style="List Bullet")
        paragraph.paragraph_format.space_after = Pt(1)
        for run in paragraph.runs:
            run.font.size = Pt(tpl.body_size)

    name = doc.add_paragraph()
    name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = name.add_run(profile.full_name or "Your Name")
    run.bold = True
    run.font.size = Pt(tpl.name_size)

    contact = contact_line(profile)
    if contact:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(contact)
        run.font.size = Pt(tpl.body_size - 0.6)
        run.font.color.rgb = GREY

    link_line = " | ".join(links(profile)[:3])
    if link_line:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(link_line)
        run.font.size = Pt(tpl.body_size - 0.6)
        run.font.color.rgb = GREY

    if content.get("headline"):
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(content["headline"])
        run.italic = True
        run.font.size = Pt(tpl.body_size + 0.8)
        run.font.color.rgb = accent

    for name_key in tpl.section_order:
        if name_key == "objective" and content.get("objective"):
            section_heading("Career Objective")
            doc.add_paragraph(content["objective"])

        elif name_key == "summary" and content.get("summary"):
            section_heading("Professional Summary")
            doc.add_paragraph(content["summary"])

        elif name_key == "skills" and (content.get("technical_skills") or content.get("skills")):
            section_heading("Technical Skills")
            skills = content.get("technical_skills") or content.get("skills") or []
            doc.add_paragraph(tpl.skills_separator.join(skills))

        elif name_key == "soft_skills" and content.get("soft_skills"):
            section_heading("Soft Skills")
            doc.add_paragraph(tpl.skills_separator.join(content["soft_skills"]))

        elif name_key == "experience" and content.get("experience"):
            section_heading("Experience")
            for role in content["experience"]:
                paragraph = doc.add_paragraph()
                run = paragraph.add_run(role.get("title", ""))
                run.bold = True
                if role.get("company"):
                    paragraph.add_run(f" — {role['company']}").bold = True
                role_meta = " | ".join(x for x in (role.get("employment_type"), role.get("dates")) if x)
                if role_meta:
                    dates = doc.add_paragraph()
                    dates.paragraph_format.space_after = Pt(2)
                    drun = dates.add_run(role_meta)
                    drun.font.size = Pt(tpl.body_size - 0.8)
                    drun.font.color.rgb = GREY
                for item in role.get("bullets") or []:
                    bullet(item)

        elif name_key == "projects" and content.get("projects"):
            section_heading("Projects")
            for project in content["projects"]:
                paragraph = doc.add_paragraph()
                paragraph.add_run(project.get("name", "")).bold = True
                tech = project.get("technologies") or []
                if tech:
                    trun = paragraph.add_run(f" | {', '.join(tech)}")
                    trun.font.size = Pt(tpl.body_size - 0.8)
                    trun.font.color.rgb = GREY
                project_meta = " | ".join(x for x in (project.get("role"), project.get("duration")) if x)
                if project_meta:
                    meta_para = doc.add_paragraph(project_meta)
                    for r in meta_para.runs:
                        r.font.size = Pt(tpl.body_size - 0.8)
                        r.font.color.rgb = GREY
                if project.get("description"):
                    doc.add_paragraph(project["description"])
                if project.get("link"):
                    link_para = doc.add_paragraph()
                    lrun = link_para.add_run(project["link"])
                    lrun.font.size = Pt(tpl.body_size - 0.8)
                    lrun.font.color.rgb = GREY
                for item in project.get("bullets") or []:
                    bullet(item)

        elif name_key == "education" and content.get("education"):
            section_heading("Education")
            for edu in content["education"]:
                paragraph = doc.add_paragraph()
                paragraph.add_run(edu.get("degree") or "").bold = True
                if edu.get("institution"):
                    paragraph.add_run(f" — {edu['institution']}")
                meta = " | ".join([x for x in (edu.get("dates"), edu.get("grade")) if x])
                if meta:
                    mrun = paragraph.add_run(f"  ({meta})")
                    mrun.font.size = Pt(tpl.body_size - 0.8)
                    mrun.font.color.rgb = GREY

        elif name_key == "certifications" and content.get("certifications"):
            section_heading("Certifications")
            for item in content["certifications"]:
                bullet(item)

        elif name_key == "achievements" and content.get("achievements"):
            section_heading("Achievements")
            for item in content["achievements"]:
                bullet(item)

        elif name_key == "workshops_presentations" and content.get("workshops_presentations"):
            section_heading("Workshops & Presentations")
            for item in content["workshops_presentations"]:
                bullet(item)

        elif name_key == "extracurricular" and content.get("extracurricular"):
            section_heading("Extracurricular Activities")
            for item in content["extracurricular"]:
                bullet(item)

    doc.save(str(output_path))
    return output_path
