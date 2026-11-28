"""Upload validation: extension, declared MIME, magic bytes and size."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import settings
from app.core.errors import ValidationError

EXTENSION_MIME = {
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document",
              "application/zip", "application/octet-stream"},
    ".txt": {"text/plain", "application/octet-stream"},
}
MAGIC = {
    ".pdf": b"%PDF",
    ".docx": b"PK\x03\x04",
}


@dataclass
class ValidatedUpload:
    filename: str
    extension: str
    content_type: str
    size: int
    content: bytes


def sanitize_filename(filename: str) -> str:
    name = Path(filename or "upload").name
    cleaned = "".join(ch for ch in name if ch.isalnum() or ch in "._- ").strip()
    return (cleaned or "upload")[:200]


def validate_upload(filename: str, content_type: str, content: bytes) -> ValidatedUpload:
    safe_name = sanitize_filename(filename)
    extension = Path(safe_name).suffix.lower()
    if extension not in settings.allowed_extensions:
        raise ValidationError(
            f"Unsupported file type '{extension or 'unknown'}'. Allowed: {', '.join(settings.allowed_extensions)}"
        )
    if not content:
        raise ValidationError("The uploaded file is empty")
    if len(content) > settings.max_upload_bytes:
        raise ValidationError(f"File is larger than the {settings.MAX_UPLOAD_MB} MB limit")

    expected_magic = MAGIC.get(extension)
    if expected_magic and not content.startswith(expected_magic):
        raise ValidationError(f"The file content is not a valid {extension.lstrip('.').upper()} document")

    declared = (content_type or "").split(";")[0].strip().lower()
    allowed_mimes = EXTENSION_MIME.get(extension, set())
    if declared and allowed_mimes and declared not in allowed_mimes:
        raise ValidationError(f"Declared content type '{declared}' does not match a {extension} file")

    if extension == ".txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            try:
                content.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise ValidationError("Text file is not readable as UTF-8") from exc

    return ValidatedUpload(
        filename=safe_name,
        extension=extension,
        content_type=declared or sorted(allowed_mimes)[0] if allowed_mimes else "application/octet-stream",
        size=len(content),
        content=content,
    )
