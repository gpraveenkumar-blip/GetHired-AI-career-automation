"""DOCX text extraction (python-docx), paragraphs and tables."""
from __future__ import annotations

import io

from docx import Document

from app.core.errors import ValidationError


def extract_text_from_docx(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
    except Exception as exc:
        raise ValidationError("The DOCX file could not be opened") from exc
    lines = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                lines.append(" | ".join(cells))
    text = "\n".join(lines).strip()
    if not text:
        raise ValidationError("The DOCX file contains no readable text")
    return text
