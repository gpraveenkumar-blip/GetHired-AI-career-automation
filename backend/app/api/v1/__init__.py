from fastapi import APIRouter

from app.api.v1 import (
    auth,
    cover_letters,
    ats,
    documents,
    emails,
    free_models,
    health,
    history,
    jobs,
    models,
    portfolios,
    profile,
    providers,
    resumes,
    settings,
    upload,
)

api_router = APIRouter()
for module in (auth, providers, models, settings, free_models, profile, upload, documents,
               resumes, cover_letters, portfolios, jobs, ats, emails, history, health):
    api_router.include_router(module.router)

__all__ = ["api_router"]
