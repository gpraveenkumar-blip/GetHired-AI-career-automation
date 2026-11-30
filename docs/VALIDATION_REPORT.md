# GetHired upgrade validation report

This report records checks performed on the upgraded source package in the available build environment.

## Checks passed

- Python compilation: `python -m compileall -q backend/app backend/tests`.
- Resume prompt factory: all 12 supported role types resolve to `resume.v4`.
- Resume schema smoke check: the extended `ResumeContent` schema accepts the new fields.
- ATS scoring smoke check: scoring returns a bounded estimate and the configured weights total 100.
- PDF and DOCX renderer smoke checks: all six existing resume templates produced non-empty files with the added resume sections.
- Frontend syntax checks: the nine modified JavaScript/JSX files transpile without TypeScript parser diagnostics.
- Alembic offline migration generation: `alembic upgrade head --sql` succeeds and the migration graph has a single head (`3a91d2e7f640`).

## Checks not completed in this environment

- Full backend pytest suite: collection is blocked because the environment does not have `bcrypt` installed (`ModuleNotFoundError`). The backend requirements file declares `bcrypt==4.2.1`.
- Frontend production bundle: not run because `frontend/node_modules` is not present. Install packages using `npm ci` before running `npm run build`.
- Live database migration and end-to-end API checks: not run against a configured PostgreSQL instance. The migration SQL was generated offline only.

## Recommended validation on the development machine

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
pytest -q

# Frontend (new terminal)
cd frontend
npm ci
npm run build
```

Back up the development database before applying migrations. Configure secrets and database settings in `backend/.env`; do not commit the real `.env` file or provider API keys.
