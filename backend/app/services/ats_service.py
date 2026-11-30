"""Glue between stored documents/resumes and the ATS scoring engine."""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, ValidationError
from app.document_processing.job_parser import JobAnalyzer
from app.models.documents import JobDescription, UploadedDocument
from app.models.generation import GeneratedResume
from app.services import profile_service
from app.services.ats_score import compare_resumes, evaluate_resume


def content_to_text(content: Dict[str, Any], profile) -> str:
    personal = content.get("personal_information") or {}
    lines = [personal.get("full_name") or profile.full_name or "",
             personal.get("email") or profile.email or "",
             personal.get("phone") or profile.phone or "",
             personal.get("location") or profile.location or ""]
    links = [personal.get("linkedin") or profile.linkedin,
             personal.get("github") or profile.github,
             personal.get("portfolio") or profile.portfolio_url]
    links = [x for x in links if x]
    if links:
        lines.append(" | ".join(links))
    if content.get("headline"):
        lines.append(content["headline"])
    if content.get("objective"):
        lines += ["CAREER OBJECTIVE", content["objective"]]
    if content.get("summary"):
        lines += ["PROFESSIONAL SUMMARY", content["summary"]]
    technical = content.get("technical_skills") or content.get("skills") or []
    if technical:
        lines += ["TECHNICAL SKILLS", " • ".join(technical)]
    if content.get("soft_skills"):
        lines += ["SOFT SKILLS", " • ".join(content["soft_skills"])]
    if content.get("experience"):
        lines.append("EXPERIENCE")
        for role in content["experience"]:
            lines.append(f"{role.get('title', '')} — {role.get('company', '')} "
                         f"{role.get('employment_type', '')} {role.get('dates', '')}".strip())
            lines += [f"• {b}" for b in role.get("bullets") or []]
    if content.get("projects"):
        lines.append("PROJECTS")
        for project in content["projects"]:
            lines.append(project.get("name", ""))
            if project.get("description"):
                lines.append(project["description"])
            if project.get("duration"):
                lines.append(project["duration"])
            if project.get("link"):
                lines.append(project["link"])
            lines += [f"• {b}" for b in project.get("bullets") or []]
    if content.get("education"):
        lines.append("EDUCATION")
        for edu in content["education"]:
            lines.append(" ".join(x for x in (edu.get("degree"), edu.get("institution"),
                                              edu.get("dates"), edu.get("grade")) if x))
    for key, label in (("certifications", "CERTIFICATIONS"),
                       ("achievements", "ACHIEVEMENTS"),
                       ("workshops_presentations", "WORKSHOPS AND PRESENTATIONS"),
                       ("extracurricular", "EXTRACURRICULAR ACTIVITIES")):
        if content.get(key):
            lines += [label, *[f"• {item}" for item in content[key]]]
    return "\n".join(line for line in lines if line)


async def resolve_analysis(db: AsyncSession, user_id: str, *,
                           job_description_id: Optional[str],
                           description: Optional[str]) -> Dict[str, Any]:
    text = description or ""
    title = company = None
    if job_description_id:
        row = await db.get(JobDescription, job_description_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Job description not found")
        text = text or row.raw_text
        title, company = row.title, row.company
        if row.analysis:
            return dict(row.analysis)
    if len(text.strip()) < 30:
        raise ValidationError("Provide a job description or a saved job_description_id")
    analyzer = JobAnalyzer(None)  # deterministic, no provider needed
    analysis, _ = await analyzer.analyze(None, title, company, text, use_llm=False)
    return analysis.model_dump()


async def load_resume(db: AsyncSession, user_id: str, *, resume_id: Optional[str],
                      document_id: Optional[str], text: Optional[str]) -> Tuple[str, Optional[Dict[str, Any]]]:
    if resume_id:
        row = await db.get(GeneratedResume, resume_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Resume not found")
        profile = await profile_service.require_current_profile(db, user_id)
        return content_to_text(row.content or {}, profile), row.content
    if document_id:
        doc = await db.get(UploadedDocument, document_id)
        if doc is None or doc.user_id != user_id:
            raise NotFoundError("Document not found")
        if not doc.extracted_text:
            raise ValidationError("This document has no extracted text yet")
        return doc.extracted_text, None
    if text and text.strip():
        return text, None
    raise ValidationError("Provide a resume_id, a document_id or text")


async def score(db: AsyncSession, user_id: str, *, analysis: Dict[str, Any],
                resume_id=None, document_id=None, text=None) -> Dict[str, Any]:
    body, structured = await load_resume(db, user_id, resume_id=resume_id,
                                         document_id=document_id, text=text)
    return evaluate_resume(body, analysis, structured=structured)


async def compare(db: AsyncSession, user_id: str, *, analysis: Dict[str, Any],
                  original_resume_id=None, original_document_id=None, original_text=None,
                  tailored_resume_id: str) -> Dict[str, Any]:
    original = await score(db, user_id, analysis=analysis, resume_id=original_resume_id,
                           document_id=original_document_id, text=original_text)
    tailored = await score(db, user_id, analysis=analysis, resume_id=tailored_resume_id)
    return compare_resumes(original, tailored)
