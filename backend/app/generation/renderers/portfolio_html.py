"""Portfolio rendering through trusted, predefined templates.

Model output is only ever used as *text inside* these templates: it is escaped,
never evaluated, never executed as code. No model-generated HTML/CSS/JS runs.
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List

from app.generation.renderers.text_utils import esc, slugify

BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:ui-sans-serif,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  color:#111827;background:#f9fafb;line-height:1.6}
.wrap{max-width:960px;margin:0 auto;padding:0 24px}
header.hero{padding:88px 0 64px;background:linear-gradient(135deg,#0f172a,#1e3a8a 60%,#4c1d95);color:#fff}
.hero h1{font-size:clamp(2rem,5vw,3.2rem);line-height:1.1;letter-spacing:-0.02em;margin-bottom:16px}
.hero p{font-size:1.15rem;color:#cbd5e1;max-width:640px}
.badge{display:inline-block;font-size:.75rem;letter-spacing:.14em;text-transform:uppercase;
  color:#a5b4fc;margin-bottom:18px}
section{padding:56px 0;border-bottom:1px solid #e5e7eb}
section:last-of-type{border-bottom:none}
h2{font-size:.8rem;letter-spacing:.16em;text-transform:uppercase;color:#4f46e5;margin-bottom:22px}
h3{font-size:1.1rem;margin-bottom:6px}
p.lead{font-size:1.05rem;color:#374151;max-width:720px}
.tags{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.tag{background:#eef2ff;color:#3730a3;border-radius:999px;padding:4px 12px;font-size:.82rem}
.grid{display:grid;gap:18px;grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:14px;padding:20px;
  box-shadow:0 1px 2px rgba(16,24,40,.04)}
.card p{color:#4b5563;font-size:.95rem}
.meta{color:#6b7280;font-size:.85rem;margin-bottom:10px}
ul.clean{list-style:none}
ul.clean li{padding:12px 0;border-bottom:1px solid #f1f5f9}
ul.clean li:last-child{border-bottom:none}
footer{padding:40px 0;color:#6b7280;font-size:.9rem;text-align:center}
a{color:#4338ca}
.contact a{margin-right:14px}
@media(max-width:640px){header.hero{padding:56px 0 40px}}
"""

TEMPLATE_VARIANTS = {
    "minimal": {"accent": "#4f46e5", "hero": "linear-gradient(135deg,#0f172a,#1e3a8a 60%,#4c1d95)"},
    "modern": {"accent": "#0ea5e9", "hero": "linear-gradient(135deg,#082f49,#0e7490 55%,#155e75)"},
    "editorial": {"accent": "#b45309", "hero": "linear-gradient(135deg,#1c1917,#44403c 60%,#78350f)"},
}


def _link(url: str, label: str) -> str:
    safe = esc(url)
    if not safe.startswith(("http://", "https://", "mailto:")):
        safe = "https://" + safe
    return f'<a href="{safe}" rel="noopener noreferrer">{esc(label)}</a>'


def render_portfolio_html(profile, content: Dict[str, Any], template: str = "minimal") -> str:
    variant = TEMPLATE_VARIANTS.get(template, TEMPLATE_VARIANTS["minimal"])
    name = profile.full_name or "Your Name"
    headline = content.get("hero_headline") or profile.headline or ""
    subheadline = content.get("hero_subheadline") or ""
    about = content.get("about") or profile.summary or ""
    skills: List[str] = content.get("skills") or list(profile.technical_skills or [])

    project_cards = []
    for project in profile.projects or []:
        summary = ""
        for item in content.get("project_summaries") or []:
            if isinstance(item, dict) and (item.get("name") or "").lower() == (project.name or "").lower():
                summary = item.get("summary") or ""
                break
        tech = "".join(f'<span class="tag">{esc(t)}</span>' for t in (project.technologies or []))
        link = _link(project.link, "View project") if project.link else ""
        project_cards.append(
            f'<article class="card"><h3>{esc(project.name)}</h3>'
            f'<p>{esc(summary or project.description or "")}</p>'
            f'<div class="tags">{tech}</div>'
            f'<p style="margin-top:12px">{link}</p></article>'
        )

    experience_items = []
    for exp in profile.experiences or []:
        dates = " – ".join([d for d in (exp.start_date, exp.end_date) if d]) or ""
        experience_items.append(
            f'<li><h3>{esc(exp.title)} · {esc(exp.company)}</h3>'
            f'<div class="meta">{esc(dates)}</div>'
            f'<p>{esc(exp.description or "")}</p></li>'
        )

    education_items = []
    for edu in profile.education or []:
        dates = " – ".join([d for d in (edu.start_date, edu.end_date) if d]) or ""
        education_items.append(
            f'<li><h3>{esc(edu.degree or "")} {esc(edu.field_of_study or "")}</h3>'
            f'<div class="meta">{esc(edu.institution)} {esc(dates)}</div></li>'
        )

    cert_items = "".join(
        f'<li><h3>{esc(cert.name)}</h3><div class="meta">{esc(cert.issuer or "")} {esc(cert.issue_date or "")}</div></li>'
        for cert in profile.certifications or []
    )

    contacts = []
    if profile.email:
        contacts.append(_link(f"mailto:{profile.email}", profile.email))
    for attr in ("linkedin", "github", "portfolio_url"):
        value = getattr(profile, attr, None)
        if value:
            contacts.append(_link(value, attr.replace("_url", "").title()))

    seo_title = content.get("seo_title") or f"{name} — Portfolio"
    seo_description = content.get("seo_description") or subheadline or about[:150]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(seo_title)}</title>
<meta name="description" content="{esc(seo_description)}">
<style>{BASE_CSS}
:root{{--accent:{variant['accent']};}}
h2{{color:var(--accent);}}
header.hero{{background:{variant['hero']};}}
</style>
</head>
<body>
<header class="hero"><div class="wrap">
  <div class="badge">{esc(profile.headline or "Portfolio")}</div>
  <h1>{esc(headline)}</h1>
  <p>{esc(subheadline)}</p>
</div></header>
<main class="wrap">
  <section id="about"><h2>About</h2><p class="lead">{esc(about)}</p></section>
  <section id="skills"><h2>Skills</h2>
    <div class="tags">{"".join(f'<span class="tag">{esc(s)}</span>' for s in skills)}</div>
  </section>
  <section id="projects"><h2>Projects</h2><div class="grid">{"".join(project_cards)}</div></section>
  <section id="experience"><h2>Experience</h2><ul class="clean">{"".join(experience_items)}</ul></section>
  <section id="education"><h2>Education</h2><ul class="clean">{"".join(education_items)}</ul></section>
  <section id="certifications"><h2>Certifications</h2><ul class="clean">{cert_items}</ul></section>
  <section id="contact"><h2>Contact</h2><p class="contact">{"".join(contacts) or esc(profile.email or "")}</p></section>
</main>
<footer><div class="wrap">© {esc(name)} · Built with GetHired</div></footer>
</body>
</html>
"""


def write_portfolio_bundle(profile, content: Dict[str, Any], template: str,
                           html_path: Path, zip_path: Path) -> tuple[Path, Path]:
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_portfolio_html(profile, content, template), encoding="utf-8")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(html_path, "index.html")
        readme = (
            f"{profile.full_name or 'Portfolio'}\n\n"
            "Static portfolio generated by GetHired.\n"
            "Upload index.html to any static host (GitHub Pages, Netlify, Vercel, S3).\n"
        )
        bundle.writestr("README.txt", readme)
    return html_path, zip_path


def copy_preview(html_path: Path, preview_dir: Path) -> Path:
    preview_dir.mkdir(parents=True, exist_ok=True)
    target = preview_dir / f"{slugify(html_path.stem)}.html"
    shutil.copyfile(html_path, target)
    return target
