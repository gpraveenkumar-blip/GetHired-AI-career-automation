"""Secure upload handling: validation, hashing, isolated storage, dedupe."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

from app.core.config import settings
from app.document_processing.docx_parser import extract_text_from_docx
from app.document_processing.pdf_parser import extract_text_from_pdf
from app.document_processing.text_parser import extract_text_from_txt
from app.document_processing.validators import ValidatedUpload, validate_upload


def sha256_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def store_upload(user_id: str, upload: ValidatedUpload) -> tuple[str, Path]:
    """Write to a per-user directory with a random name (no user-controlled paths)."""
    directory = settings.storage_path / "uploads" / user_id
    directory.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{upload.extension}"
    path = directory / stored_name
    tmp_path = path.with_suffix(path.suffix + ".part")
    with open(tmp_path, "wb") as handle:
        handle.write(upload.content)
    os.replace(tmp_path, path)  # atomic
    return stored_name, path


def extract_text(upload: ValidatedUpload) -> str:
    if upload.extension == ".pdf":
        return extract_text_from_pdf(upload.content)
    if upload.extension == ".docx":
        return extract_text_from_docx(upload.content)
    if upload.extension == ".txt":
        return extract_text_from_txt(upload.content)
    from app.core.errors import ValidationError

    raise ValidationError(f"No parser for {upload.extension}")


__all__ = ["validate_upload", "store_upload", "extract_text", "sha256_of", "ValidatedUpload"]
