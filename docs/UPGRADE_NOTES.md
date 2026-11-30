# GetHired incremental upgrade notes

This release extends the existing GetHired application. It does not replace the existing FastAPI, SQLAlchemy/Alembic, React/Vite, authentication or multi-provider LLM architecture.

## Added and extended workflows

- Resume Writing Guide based on the supplied classroom notes, including personal information, fresher objective/experienced summary, education ordering, technical and soft skills, internships/work types, projects, achievements, certifications, workshops, presentations and extracurricular activities.
- Resume prompt version `resume.v4`, preserving the role-specific profiles and legacy `skills` output field while adding typed sections for personal information, career objective, technical/soft skills, employment type, project role/duration, workshops and extracurricular activities.
- Career Profile fields for career objective, project role and workshops/presentations, with extraction/import, version snapshots and restore support.
- Resume PDF/DOCX rendering for the additional resume sections across the existing six templates.
- Editable application email templates based on the supplied PDF: experienced candidate, fresher and interview follow-up. The editor supports copy and TXT/PDF/DOCX export.
- Job description upload (PDF/DOCX) connected to the existing job analyzer.
- Original-versus-tailored ATS comparison from an uploaded resume and a generated tailored resume.
- Approval-gated tailoring continues to save a separate resume version and does not overwrite the original upload.
- ATS scoring is deterministic, documented and labelled as an estimate, not an employer ATS result or a shortlisting prediction.

## Database migrations

Two new migrations are included after the existing project migrations:

- `6f92b2a1c4d8`: adds `career_profiles.workshops_presentations`.
- `3a91d2e7f640`: adds `career_profiles.career_objective` and `projects.role`.

Apply migrations from the backend directory:

```powershell
cd backend
alembic upgrade head
```

## Local validation

```powershell
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
pytest -q

# Frontend
cd ..\frontend
npm ci
npm run build
```

The source package should be configured with the environment variables described in `backend/.env.example`. Do not commit a real `.env` file or provider API keys.
