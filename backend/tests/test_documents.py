import io

import pymupdf
import pytest
from docx import Document
from reportlab.pdfgen import canvas

from app.document_processing.docx_parser import extract_text_from_docx
from app.document_processing.extraction_normalizer import normalize_extraction
from app.document_processing.pdf_parser import extract_text_from_pdf
from app.document_processing.resume_extractor import heuristic_extract, split_sections
from app.document_processing.validators import validate_upload
from app.core.errors import ValidationError


def make_pdf(text: str) -> bytes:
    buffer = io.BytesIO()
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in text.splitlines():
        page.insert_text((60, y), line[:110])
        y += 14
    doc.save(buffer)
    doc.close()
    return buffer.getvalue()


def make_docx(text: str) -> bytes:
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_pdf_and_docx_text_extraction(resume_text):
    pdf_text = extract_text_from_pdf(make_pdf(resume_text))
    assert "Test User" in pdf_text
    assert "FastAPI" in pdf_text

    docx_text = extract_text_from_docx(make_docx(resume_text))
    assert "Acme Corp" in docx_text


def test_validator_rejects_wrong_extension_and_magic():
    with pytest.raises(ValidationError):
        validate_upload("resume.exe", "application/octet-stream", b"MZ....")
    with pytest.raises(ValidationError):
        validate_upload("resume.pdf", "application/pdf", b"not a pdf at all")
    with pytest.raises(ValidationError):
        validate_upload("empty.txt", "text/plain", b"")


def test_validator_rejects_oversized(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "MAX_UPLOAD_MB", 1)
    with pytest.raises(ValidationError):
        validate_upload("big.txt", "text/plain", b"x" * (1024 * 1024 + 10))


def test_sections_and_heuristic_extraction(resume_text):
    sections = split_sections(resume_text)
    assert sections["skills"]
    data = heuristic_extract(resume_text)
    assert data["full_name"] == "Test User"
    assert data["email"] == "test.user@example.com"
    assert "Python" in data["technical_skills"]
    assert data["experiences"] and data["experiences"][0]["company"] == "Acme Corp"
    assert data["education"][0]["institution"] == "State University"
    assert data["projects"][0]["name"] == "Career Automation API"


def test_normalizer_drops_invented_contact_details(resume_text):
    raw = {"full_name": "Test User", "email": "someone.else@example.com",
           "phone": "+1 555 0100", "technical_skills": ["Python", "COBOL"]}
    result = normalize_extraction(raw, resume_text)
    assert result.email == "test.user@example.com"      # from the document, not the model
    assert result.phone in (None, "+91 98765 43210")
    assert "COBOL" not in result.technical_skills


async def test_upload_resume_extracts_and_is_isolated(client, auth, resume_text, mock_provider):
    files = {"file": ("resume.txt", resume_text.encode(), "text/plain")}
    response = await client.post("/api/v1/upload/resume", headers=auth, files=files)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["document"]["status"] == "extracted"
    assert body["document"]["extraction_confidence"] > 0

    status = await client.get(f"/api/v1/upload/{body['document']['id']}/status", headers=auth)
    assert status.status_code == 200
    assert status.json()["extraction"]["full_name"] == "Test User"


async def test_duplicate_upload_detected(client, auth, resume_text):
    files = {"file": ("resume.txt", resume_text.encode(), "text/plain")}
    first = await client.post("/api/v1/upload/resume", headers=auth, files=files)
    second = await client.post("/api/v1/upload/resume", headers=auth, files=files)
    assert second.status_code == 201
    assert second.json()["document"]["id"] == first.json()["document"]["id"]
    assert "already uploaded" in second.json()["message"]


async def test_upload_rejects_bad_file(client, auth):
    response = await client.post("/api/v1/upload/resume", headers=auth,
                                 files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    assert response.status_code == 422


async def test_document_list_download_delete(client, auth, resume_text):
    files = {"file": ("resume.txt", resume_text.encode(), "text/plain")}
    doc = (await client.post("/api/v1/upload/resume", headers=auth, files=files)).json()["document"]

    listing = await client.get("/api/v1/documents", headers=auth)
    assert listing.status_code == 200
    assert listing.json()["total"] == 1

    download = await client.get(f"/api/v1/documents/{doc['id']}/download", headers=auth)
    assert download.status_code == 200
    assert b"Test User" in download.content

    assert (await client.delete(f"/api/v1/documents/{doc['id']}", headers=auth)).status_code == 204
    assert (await client.get(f"/api/v1/documents/{doc['id']}", headers=auth)).status_code == 404
