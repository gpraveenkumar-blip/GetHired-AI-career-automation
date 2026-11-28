from __future__ import annotations

from app.core.errors import ValidationError


def extract_text_from_txt(content: bytes) -> str:
    for encoding in ("utf-8", "latin-1"):
        try:
            text = content.decode(encoding).strip()
            if not text:
                raise ValidationError("The text file is empty")
            return text
        except UnicodeDecodeError:
            continue
    raise ValidationError("The text file could not be decoded")
