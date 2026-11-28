"""Cover letter PDF/DOCX rendering."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from docx import Document
from docx.shared import Pt
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.generation.renderers.text_utils import contact_line, xml_esc


def _paragraphs(profile, content: Dict[str, Any]) -> list[str]:
    blocks = [content.get("greeting", "Dear Hiring Manager,")]
    blocks.extend(content.get("paragraphs") or [])
    if content.get("closing"):
        blocks.append(content["closing"])
    signature = content.get("signature") or profile.full_name or ""
    if signature:
        blocks.append(signature)
    if content.get("contact_line"):
        blocks.append(content["contact_line"])
    return [b for b in blocks if b]


def render_cover_letter_pdf(profile, content: Dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=15.5, spaceAfter=9)
    header = ParagraphStyle("Header", parent=styles["Normal"], fontSize=10, leading=14,
                            textColor="#374151", spaceAfter=2)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm,
                            title=f"Cover Letter — {content.get('job_title', '')}")
    story = []
    if profile.full_name:
        story.append(Paragraph(xml_esc(profile.full_name), ParagraphStyle(
            "Name", parent=styles["Title"], fontSize=16, alignment=0, spaceAfter=2)))
    line = contact_line(profile)
    if line:
        story.append(Paragraph(xml_esc(line), header))
    story.append(Spacer(1, 10))
    for block in _paragraphs(profile, content):
        story.append(Paragraph(xml_esc(block), body))
    doc.build(story)
    return output_path


def render_cover_letter_docx(profile, content: Dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    if profile.full_name:
        run = doc.add_paragraph().add_run(profile.full_name)
        run.bold = True
        run.font.size = Pt(15)
    line = contact_line(profile)
    if line:
        paragraph = doc.add_paragraph(line)
        paragraph.runs[0].font.size = Pt(9.5)
    doc.add_paragraph()
    for block in _paragraphs(profile, content):
        paragraph = doc.add_paragraph(block)
        paragraph.paragraph_format.space_after = Pt(8)
    doc.save(str(output_path))
    return output_path
