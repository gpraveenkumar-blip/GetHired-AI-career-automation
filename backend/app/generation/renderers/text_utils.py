from __future__ import annotations

import html
import re


def esc(value: str) -> str:
    return html.escape(str(value or ""), quote=False)


def xml_esc(value: str) -> str:
    text = str(value or "")
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def contact_line(profile) -> str:
    parts = [profile.email, profile.phone, profile.location]
    return " | ".join([p for p in parts if p])


def links(profile) -> list[str]:
    out = []
    for attr in ("linkedin", "github", "portfolio_url"):
        value = getattr(profile, attr, None)
        if value:
            out.append(value)
    for key, value in (getattr(profile, "social_links", None) or {}).items():
        if isinstance(value, str) and value and value not in out:
            out.append(value)
    return out


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")
    return slug or "portfolio"
