"""Logging with credential redaction."""
from __future__ import annotations

import logging
import re

REDACT_PATTERNS = [
    re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._\-]+"),
    re.compile(r"(?i)(x-api-key\s*:\s*)[^\s,]+"),
    re.compile(r"(?i)(api[_-]?key[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]{6,}"),
    re.compile(r"sk-[A-Za-z0-9]{10,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
]


def redact(text: str) -> str:
    if not text:
        return text
    out = text
    for pattern in REDACT_PATTERNS:
        if pattern.groups:
            out = pattern.sub(lambda m: m.group(1) + "***redacted***", out)
        else:
            out = pattern.sub("***redacted***", out)
    return out


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        try:
            msg = record.getMessage()
            redacted = redact(msg)
            if redacted != msg:
                record.msg = redacted
                record.args = ()
        except Exception:
            pass
        return True


def configure_logging(level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
