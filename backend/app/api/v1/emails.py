from __future__ import annotations

from typing import List
from io import BytesIO
import html

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from docx import Document

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.prompts.email.templates import list_templates
from app.schemas.email import EmailExportRequest, EmailGenerateRequest, EmailRead, EmailTemplateRead
from app.services import email_service

router = APIRouter(prefix="/emails", tags=["emails"])


@router.get("/templates", response_model=List[EmailTemplateRead])
async def templates():
    return [EmailTemplateRead(**item) for item in list_templates()]


@router.post("/generate", response_model=EmailRead)
async def generate(payload: EmailGenerateRequest, db: AsyncSession = Depends(get_db),
                   user: User = Depends(get_current_user)):
    return EmailRead(**await email_service.generate_email(db, user.id, payload))


@router.post("/export")
async def export_email(payload: EmailExportRequest, format: str = Query("pdf", pattern="^(pdf|docx)$"),
                       user: User = Depends(get_current_user)):
    """Export the current edited email as a PDF or editable DOCX."""
    safe_subject = payload.subject.replace("\r", " ").replace("\n", " ").strip()
    if format == "pdf":
        buffer = BytesIO()
        document = SimpleDocTemplate(buffer, pagesize=A4, title=safe_subject,
                                     leftMargin=48, rightMargin=48, topMargin=48, bottomMargin=48)
        styles = getSampleStyleSheet()
        body_style = styles["BodyText"]
        body_style.leading = 15
        story = [Paragraph("<b>Subject:</b> " + html.escape(safe_subject), styles["Heading3"]), Spacer(1, 16)]
        for paragraph in payload.body.splitlines():
            if paragraph.strip():
                story.append(Paragraph(html.escape(paragraph.strip()), body_style))
            else:
                story.append(Spacer(1, 8))
        document.build(story)
        content = buffer.getvalue()
        media_type = "application/pdf"
        filename = "gethired_application_email.pdf"
    else:
        document = Document()
        document.add_heading("Job Application Email", level=1)
        paragraph = document.add_paragraph()
        paragraph.add_run("Subject: ").bold = True
        paragraph.add_run(safe_subject)
        document.add_paragraph()
        for paragraph_text in payload.body.splitlines():
            document.add_paragraph(paragraph_text)
        buffer = BytesIO()
        document.save(buffer)
        content = buffer.getvalue()
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = "gethired_application_email.docx"
    from fastapi.responses import Response
    return Response(content=content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
