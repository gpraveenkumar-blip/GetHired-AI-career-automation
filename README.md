# GetHired

**One Verified Profile. ATS-Ready Resumes. Better Job Applications.**

GetHired turns a single verified career profile into an ATS-ready resume, a tailored cover
letter and a portfolio website — using **any** AI provider: cloud, local or a custom endpoint
you configure yourself.

This is an existing working application that has been extended incrementally: a FastAPI backend with a provider-agnostic LLM engine, document processing, structured generation with a fact guard, PDF/DOCX/HTML rendering, approval-gated resume tailoring, deterministic ATS compatibility scoring, encrypted credentials and a React dashboard connected to the real API.

---

## 1. What is in the box

| Area | Implementation |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, PostgreSQL |
| LLM layer | 18 provider adapters behind one interface, capability detection, fallback, structured output |
| Documents | PDF (PyMuPDF), DOCX (python-docx), TXT, validation, hashing, dedupe |
| Generation | Resume, cover letter, portfolio, job analysis, tailored resume proposals and editable application emails |
| ATS & tailoring | Job-description skills analysis, gap plans, approval-gated resume tailoring, deterministic ATS score and original-vs-tailored comparison |
| Resume content | Fresher objectives, experienced summaries, technical/soft skills, classified internship types, project roles/dates, workshops and extracurricular activities |
| Rendering | ReportLab (PDF), python-docx (DOCX), trusted HTML templates (portfolio) |
| Background | ARQ + Redis worker, or eager in-process mode for single-node deployments |
| Frontend | React 18, Vite, Tailwind, Framer Motion, Lucide — real API calls, no mocks |
| Tests | pytest suite covering API, services, schemas, providers and generation (mocked provider transports where configured) |

### Supported providers

Cloud: Sarvam AI, OpenAI, Google Gemini, Anthropic, Groq, OpenRouter, DeepSeek, Mistral,
Together AI, Fireworks AI, Cerebras.
Local: Ollama, LM Studio, vLLM, llama.cpp server, LocalAI.
Custom: any OpenAI-compatible endpoint, or a fully custom REST provider (paths, auth header,
response JSON path, model list and capabilities are all configurable).

---

## 2. Architecture

The existing React application also includes a Resume Writing Guide (`/resume-guide`) based on the supplied classroom notes. It covers resume sections, education order, technical/soft skills, internship classification, projects, achievements, certifications, workshops, presentations and extracurricular activities.

```
backend/app/
  api/v1/            HTTP surface (auth, providers, models, settings, profile, upload,
                     documents, resumes, cover-letters, portfolios, jobs, emails, ats, history, health)
  core/              config, JWT + password security, Fernet credential encryption,
                     error model, logging with redaction, rate limiting
  database/          async engine/session, declarative base
  models/            users, career_profiles + children, ai_providers, ai_models,
                     user_ai_settings, uploaded_documents, job_descriptions,
                     generated_*, generation_history, background_tasks, audit_logs
  schemas/           Pydantic request/response contracts
  llm/               base.py interfaces.py registry.py manager.py router.py
                     model_discovery.py connection_tester.py response_normalizer.py
                     structured_output.py fallback.py providers/*
  document_processing/ upload validators pdf_parser docx_parser text_parser
                     resume_extractor job_parser extraction_normalizer
  prompts/           resume/ cover_letter/ portfolio/ job_analysis/ extraction/ validation/
  generation/        resume_pipeline cover_letter_pipeline portfolio_pipeline
                     matching fact_guard context renderers/*
  services/          profile_service document_service history tailoring email_service ats_service ats_score
  tasks/             queue (eager | arq), handlers, worker
  utils/             URL guard (SSRF protection)
```

**Layering rule:** the API depends on services, services depend on the LLM *interfaces*, and only
`app/llm/providers/*` knows a provider's wire format. No business logic imports a provider SDK.

### The LLM contract

Every adapter implements exactly five operations:

```python
async def generate(request: LLMRequest) -> LLMResponse
async def generate_structured(request, schema) -> LLMResponse
async def validate_connection() -> ConnectionResult
async def list_models() -> list[ModelInfo]
async def get_capabilities(model=None) -> ProviderCapabilities
```

Capabilities are **detected, never assumed**: JSON-schema support, JSON mode, tool calling,
streaming, vision and context window are inferred per model id, and `generate_structured`
degrades to prompt-driven JSON when native schema support is absent. Everything is normalized
into one `LLMResponse`.

### Routing and fallback

```
task (resume | cover_letter | portfolio | job_analysis | extraction)
   -> task route (provider + model + fallbacks)
   -> default provider
   -> first enabled provider
```

Fallback is **opt-in and transparent**. Only transient failures (timeout, rate limit, upstream
5xx) move down the chain. Authentication and validation failures never fall back, and with
fallback disabled the primary provider's error is returned as-is.

### Anti-fabrication

1. Prompts forbid invented facts and are versioned (`resume.v4`, `cover_letter.v2`, …).
2. Output is validated against a Pydantic model.
3. A deterministic **fact guard** removes bullets containing numbers absent from the profile,
   drops skills the profile does not list, and drops roles/projects that do not exist.
4. Removed items are reported in `content.validation.removed_items`, never silently kept.

---

## 3. Quick start with Docker

```powershell
cd gethired
Copy-Item backend\.env.example backend\.env
# edit backend\.env: set SECRET_KEY and ENCRYPTION_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
docker compose up --build
```

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/api/v1/health

---

## 4. Local development (Windows PowerShell)

```powershell
# 1. Backend
cd gethired\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# 2. Start PostgreSQL and Redis (Docker is easiest)
docker run --name gethired-db -e POSTGRES_USER=gethired -e POSTGRES_PASSWORD=gethired `
  -e POSTGRES_DB=gethired -p 5432:5432 -d postgres:16-alpine
docker run --name gethired-redis -p 6379:6379 -d redis:7-alpine

# 3. Migrate and run
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 4. Worker (only when TASK_MODE=arq)
arq app.tasks.worker.WorkerSettings

# 5. Frontend (new terminal)
cd gethired\frontend
npm install
npm run dev
```

Without Docker for the database, point `DATABASE_URL` at any PostgreSQL instance. For a quick
SQLite run: `DATABASE_URL=sqlite+aiosqlite:///./gethired.db`.

---

## 5. API surface

| Group | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Providers | `GET /providers/catalog`, `POST/GET /providers`, `GET/PUT/DELETE /providers/{id}`, `PUT /providers/{id}/api-key`, `POST /providers/{id}/rotate-key`, `POST /providers/{id}/test`, `GET /providers/{id}/models`, `POST /providers/app` |
| Models | `GET /models`, `POST /models/refresh` |
| AI settings | `GET/PUT /settings/ai`, `PUT /settings/ai/tasks/{task}` |
| Profile | `POST/GET/PUT/DELETE /profile`, `GET /profile/versions`, `POST /profile/versions/{id}/restore`, `GET /profile/export`, `POST /profile/import` |
| Upload | `POST /upload/resume`, `POST /upload/job-description`, `POST /upload/text`, `GET /upload/{id}/status` |
| Generation | `POST /resumes/generate`, `GET /resumes`, `GET /resumes/templates`, `GET /resumes/{id}`, `GET /resumes/{id}/download`, `DELETE /resumes/{id}`; approval-gated tailoring via `/resumes/tailor/plan` and `/resumes/tailor/{proposal_id}/approve` or `/reject` |
| Jobs | `POST /jobs/analyze` (pasted text or uploaded `document_id`), `/jobs/match`, `/jobs/gap-plan`, `/jobs/gap-plan/apply`, `/jobs/requirements`, plus saved job CRUD |
| ATS | `POST /ats/score` and `POST /ats/compare` for estimated scoring and original-vs-tailored comparison |
| Email | `GET /emails/templates`, `POST /emails/generate`, `POST /emails/export` (PDF/DOCX) |
| Upload & documents | `POST /upload/resume`, `/upload/job-description`, `/upload/text`; document list, status, download and delete endpoints |
| Ops | `GET /health`, `GET /health/providers`, `GET /history` |

Errors are consistent:

```json
{"error": {"code": "provider_auth_error", "message": "OpenAI rejected the credential: ...",
           "details": {}, "request_id": "..."}}
```

---

## 6. Security model

- **Credentials**: Fernet (AES-128-CBC + HMAC) at rest, keys from `ENCRYPTION_KEY` (never in the
  database), `MultiFernet` for rotation, only a masked hint is ever returned, nothing is logged.
- **Auth**: bcrypt password hashing, JWT bearer tokens, per-user data isolation on every query.
- **Uploads**: extension + declared MIME + magic-byte validation, size limits, random stored
  filenames inside a per-user directory, SHA-256 duplicate detection.
- **SSRF**: provider base URLs are validated; loopback requires `ALLOW_LOCAL_PROVIDERS`, private
  ranges require `ALLOW_PRIVATE_NETWORK_PROVIDERS` or an allowlist, and cloud metadata IPs are
  always blocked.
- **Prompt injection**: uploaded documents and job descriptions are treated as data, delimited in
  the prompt and explicitly marked untrusted.
- **No code execution**: portfolio sites are rendered from trusted templates with escaped content;
  model output is never evaluated as HTML/JS/Python.
- **Rate limiting**: per-identity fixed window (Redis when available, in-process otherwise).
- **Audit log** for registration, login and provider mutations.

---

## 7. Testing

```powershell
cd gethired\backend
pytest -q
```

The test suite covers auth and token handling, encryption + key rotation, provider CRUD, credential
replacement/deletion, model discovery, local and cloud adapters over mocked HTTP transports,
routing and fallback, structured-output parsing and validation, PDF/DOCX parsing, upload validation
and deduplication, extraction normalisation, profile versioning, resume/cover-letter/portfolio
generation, document export, job analysis and matching, background tasks, user isolation and rate limiting.

Real-API integration tests are optional: add a provider through the UI and use the same
endpoints — the test suite itself never needs network access.

---

## 8. Deployment notes

- **Render/Railway**: deploy `backend` with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`,
  run `alembic upgrade head` as a release command, attach managed PostgreSQL and Redis, set
  `ENV=production`, `TASK_MODE=arq` and a strong `SECRET_KEY`/`ENCRYPTION_KEY`.
- **Vercel**: deploy `frontend` with `VITE_API_URL=https://your-api.example.com/api/v1`.
- **Local models on a hosted deployment**: `localhost` inside the container is the *backend
  machine*, not the visitor's laptop. To use a user's own Ollama you need a reachable URL, and
  private ranges stay blocked unless the operator opts in.
- Storage is local disk by default (`STORAGE_DIR`); mount a volume in production or swap
  `document_service`/renderers for object storage.

## 9. Running the whole stack with Docker

```powershell
Copy-Item backend\.env.example backend\.env    # then set SECRET_KEY and ENCRYPTION_KEY
docker compose up --build -d
docker compose ps
```

| URL | Service |
|---|---|
| http://localhost:5173 | React UI (nginx) |
| http://localhost:8000/docs | API documentation |
| http://localhost:8000/api/v1/health | health check |

Both app containers wait for their dependency before starting (the API for
PostgreSQL, the worker for Redis) and carry `restart: unless-stopped`, so a slow
database start no longer crashes them.

**If the containers cannot resolve each other** (`Name or service not known` for
`db`, or a timeout to `redis:6379`), that is Docker's embedded DNS, not the app:

```powershell
docker compose config | Select-String "DATABASE_URL|REDIS_URL"   # expect @db:5432 and redis://redis
docker compose run --rm --no-deps backend python -c "import socket; print(socket.gethostbyname('db'))"
docker compose down; docker network prune -f; docker compose up -d
wsl --shutdown    # then restart Docker Desktop
```

**`host not found in upstream "backend"`** — nginx started before the API container
existed. The shipped `frontend/nginx.conf` resolves the upstream at request time via
Docker's DNS and `docker-compose.yml` waits for a healthy backend, so this should not
happen; if you see it on an old image, rebuild: `docker compose up --build -d frontend`.

A VPN on the host is the usual cause. Docker Desktop -> Settings -> Docker Engine
with `"dns": ["8.8.8.8", "1.1.1.1"]` fixes it permanently.

## 10. Free-only mode

GetHired can run entirely on free tiers. One env var controls which provider
serves which task:

```env
FREE_ONLY=true
FREE_MODEL_CHAIN=freellmapi:auto,openrouter:vendor/model:free,opencode:big-pickle,kilo:kilo-auto/free,groq:openai/gpt-oss-120b,ollama:llama3.2
```

Order is priority: the router tries the first slot, then the rest, and only
transient failures (timeout, 429, 5xx) move down the chain. `FREE_ONLY=true`
rejects any paid model ID with a `422 validation_error`, at route-setting time
and again at generation time.

| Provider | Free identified by | Auth | Quota handling |
|---|---|---|---|
| FreeLLMAPI | everything (router only calls free tiers) | unified key | delegated to the router |
| OpenRouter | `:free` suffix | key | enforced: 20/min, 50/day |
| OpenCode Zen | `-free` suffix + allowlist | key, or opt-in `public` token | none (retry-after only) |
| Kilo Gateway | `:free`, `kilo-auto/free` | optional (anonymous free) | enforced: 200/hour anonymous |
| Groq | per-model free allowlist | key | enforced: RPM + daily tokens |
| Ollama | everything | none | none (local) |

`GET /api/v1/free-models` shows the effective chain, each slot's policy and
remaining quota; `POST /api/v1/free-models/apply` provisions the provider
records and rewrites every task route in one call. The UI exposes both from
**AI Provider Settings → Free-only chain**.

FreeLLMAPI is self-hosted: install it, add your provider keys in its dashboard,
then point `FREELLMAPI_BASE_URL` at it (`http://host.docker.internal:3001/v1`
from Docker). Free tiers have no SLA and some log prompts, so treat this mode as
a development and demo configuration.

## 11. Deliberate limits

- ATS compatibility scoring is a transparent, deterministic estimate based on the documented 100-point model. It is not an employer ATS result and does not predict shortlisting or interviews.
- No scraping of job boards; you paste or upload the posting. PDF/DOCX job-description uploads are parsed and linked to the saved analysis.
- The three supplied course email templates (experienced application, fresher application and interview follow-up) are editable and exportable as TXT, PDF or DOCX.
- Tailoring is approval-gated: users review and edit proposed summary, objective, skills and experience/project bullets before a separate resume version is saved. Original uploads are retained.
- Structured extraction always keeps a deterministic parser, so resume import works with zero AI
  providers configured — but *generation* requires a provider and never fakes output.
- Single-tenant style accounts: no teams, billing or email verification yet.
