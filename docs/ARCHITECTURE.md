# GetHired architecture notes

## Request lifecycle (resume generation)

```
POST /api/v1/resumes/generate
  -> auth dependency (JWT -> user)
  -> rate limiter dependency
  -> ResumeGenerationService
       1. resolve job description (inline, saved row, or title)
       2. JobAnalyzer: deterministic parse + optional LLM pass -> JobAnalysis
       3. rank projects / skills by overlap with keywords
       4. PromptTemplate("resume.<role>", version) -> system + user prompt
       5. ModelRouter.run(task="resume")
            plan(): task route -> default -> first enabled, plus fallbacks
            execute_with_fallback(): retries transient failures only
            provider.generate_structured(): capability-aware JSON request
       6. ResumeContent.model_validate(structured output)
       7. fact guard: numbers, skills, employers, projects
       8. render PDF (ReportLab) + DOCX (python-docx)
       9. persist GeneratedResume + GenerationHistory
  -> ResumeRead
```

## Why a registry, not conditionals

`app/llm/registry.py` maps `provider_key -> ProviderSpec(adapter, defaults, capabilities)`.
Adding a provider is one module plus one registry entry; routers, services and tests never
branch on provider names.

## Capability detection

`infer_capabilities(model_id)` classifies structured output, JSON schema, tools, vision and
context window from the model id, and provider-declared metadata overrides the heuristics.
`generate_structured` then chooses: native `json_schema` -> `json_object` -> prompt instruction.
Ollama uses its native `format: "json"`; Gemini uses `responseMimeType` + `responseSchema`
(sanitized to the supported subset).

## Task routing data

`user_ai_settings.task_routes`:

```json
{
  "resume":        {"provider_id": "…", "model": "gemini-2.0-flash", "fallbacks": ["…"]},
  "cover_letter":  {"provider_id": "…", "model": "sarvam-m", "fallbacks": []},
  "portfolio":     {"provider_id": "…", "model": "gpt-4o-mini", "fallbacks": []},
  "job_analysis":  {"provider_id": "…", "model": "llama-3.3-70b-versatile", "fallbacks": []}
}
```

A per-request `provider_id`/`model` overrides the plan for one call without changing settings.

## Background tasks

`app/tasks/queue.submit()` writes a `background_tasks` row first, then either awaits the handler
(eager mode) or enqueues an ARQ job (`TASK_MODE=arq`). The worker re-reads the row, marks it
running, dispatches by `task_type` and records `result` or `error`. Handlers are registered in
`app/tasks/handlers.py`.

## Data model relationships

```
users 1--n career_profiles 1--n education | experience | projects | certifications
users 1--n ai_providers 1--n ai_models
users 1--1 user_ai_settings
users 1--n uploaded_documents, job_descriptions, generated_*, background_tasks, audit_logs
generated_cover_letters -> generated_resumes (optional)
```

All child tables cascade on profile deletion; provider deletion nulls the default-provider
reference; every list endpoint filters by `user_id`.


## Free-model pool

```
FREE_MODEL_CHAIN="freellmapi:auto,openrouter:...:free,opencode:big-pickle,kilo:kilo-auto/free,groq:openai/gpt-oss-120b,ollama:llama3.2"
        |
        v
free_pool.parse_chain()  ->  [FreeSlot(provider_key, model, priority)]
        |
        v
free_tiers.policy_for(provider_key)  ->  is_free() + auth_mode + quota_mode
        |
        v
apply_chain(): provisions AiProvider rows (key from env, model in extra_config.preferred_model)
              and writes task_routes for every task: primary + ordered fallbacks
        |
        v
ModelRouter.run(): assert_model_allowed -> quota_tracker.check -> provider -> record()
```

- `quota_mode=enforced` providers are counted locally (RPM/RPD/TPD in memory, one worker).
- `quota_mode=delegated` (FreeLLMAPI) is never counted locally: the router upstream owns it.
- A 429 carries `retry_after`, which `BaseProvider._post` waits out up to
  `QUOTA_RETRY_MAX_SECONDS` before the chain falls through.
- `X-Routed-Via` from FreeLLMAPI is preserved in `LLMResponse.raw` and surfaced on
  `RouteResult.routed_via`, so you can see which upstream actually answered.


## Job-targeted resume workflow

```
POST /api/v1/jobs/analyze (pasted description or uploaded document_id)
  -> JobAnalyzer -> stored JobDescription.analysis
  -> /jobs/match, /jobs/gap-plan and /jobs/requirements

POST /api/v1/resumes/tailor/plan
  -> ResumeGenerationService.produce (no resume saved)
  -> TailoringProposal with source profile version and proposed sections
  -> frontend review/edit/approve/reject
  -> POST /api/v1/resumes/tailor/{proposal_id}/approve
  -> factual validation -> persist a separate resume version

POST /api/v1/ats/score or /api/v1/ats/compare
  -> resolve the same job analysis
  -> deterministic ATS compatibility evaluation
  -> weighted score, gaps and original-vs-tailored comparison
```

The ATS score weights keyword alignment (25), skills (20), experience (15), education (10),
projects/achievements (10), formatting (10), contact completeness (5) and readability (5).
It is a GetHired estimate, not an employer ATS score or a shortlisting prediction.

Email templates supplied with the project are maintained in `app/prompts/email/templates.py`.
The PDF template, DOCX template and text editor all use the same subject/body content; export
formatting is handled by `/api/v1/emails/export`.
