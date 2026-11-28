"""PDF text extraction (PyMuPDF)."""
from __future__ import annotations

import pymupdf

from app.core.errors import ValidationError


def extract_text_from_pdf(content: bytes) -> str:
    try:
        document = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise ValidationError("The PDF could not be opened") from exc
    if document.is_encrypted and not document.authenticate(""):
        document.close()
        raise ValidationError("Password-protected PDFs are not supported")
    chunks = []
    try:
        for page in document:
            chunks.append(page.get_text("text"))
    finally:
        document.close()
    text = "\n".join(chunks).strip()
    if not text:
        raise ValidationError("No selectable text found in the PDF. Upload a text-based PDF, not a scan.")
    return text
