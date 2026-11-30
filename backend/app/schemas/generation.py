from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from typing import get_origin

from pydantic import BaseModel, ConfigDict, Field, field_validator

ROLE_TYPES = [
    "fresher", "experienced", "ai_ml_engineer", "generative_ai_engineer", "llm_engineer",
    "rag_engineer", "data_scientist", "software_engineer", "python_developer",
    "full_stack_developer", "computer_vision_engineer", "custom",
]


class NullTolerantModel(BaseModel):
    """Generated content models tolerate sloppy free-model output.

    Free tiers routinely emit ``null`` for string fields or ``null`` entries
    inside arrays. Coercing those to empty values keeps a usable draft instead
    of turning the whole request into a 500. Anything that is still the wrong
    shape is rejected by the normal validators.
    """

    @field_validator("*", mode="before")
    @classmethod
    def _coerce_nullish(cls, value: Any, info):  # noqa: ANN001
        field = cls.model_fields.get(info.field_name)
        annotation = field.annotation if field else None
        if value is None:
            if annotation is str:
                return ""
            if annotation is list or get_origin(annotation) is list:
                return []
            return None
        if isinstance(value, list):
            return [item for item in value
                    if item is not None and not (isinstance(item, str) and not item.strip())]
        if isinstance(value, str):
            return value.strip()
        return value


class ResumePersonalInformation(NullTolerantModel):
    full_name: str = ""
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None


class ResumeExperienceBlock(NullTolerantModel):
    company: str = ""
    title: str = ""
    employment_type: Optional[str] = None
    dates: str = ""
    bullets: List[str] = Field(default_factory=list)


class ResumeProjectBlock(NullTolerantModel):
    name: str = ""
    description: Optional[str] = None
    role: Optional[str] = None
    duration: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    link: Optional[str] = None
    bullets: List[str] = Field(default_factory=list)


class ResumeEducationBlock(NullTolerantModel):
    institution: str = ""
    degree: str = ""
    dates: str = ""
    grade: Optional[str] = None


class ResumeContent(NullTolerantModel):
    personal_information: ResumePersonalInformation = Field(default_factory=ResumePersonalInformation)
    headline: str = ""
    objective: Optional[str] = None
    summary: str = ""
    # `skills` is retained for compatibility with resume.v3 consumers.
    skills: List[str] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    experience: List[ResumeExperienceBlock] = Field(default_factory=list)
    projects: List[ResumeProjectBlock] = Field(default_factory=list)
    education: List[ResumeEducationBlock] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    keywords_used: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    workshops_presentations: List[str] = Field(default_factory=list)
    extracurricular: List[str] = Field(default_factory=list)


class ResumeGenerateRequest(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    job_description: Optional[str] = Field(default=None, max_length=20000)
    job_description_id: Optional[str] = None
    role_type: str = "software_engineer"
    tone: str = "professional"
    max_bullets_per_role: int = Field(default=4, ge=1, le=6)
    provider_id: Optional[str] = None
    model: Optional[str] = None
    template: Optional[str] = Field(default=None, description="classic | compact | modern")
    async_generation: bool = False


class ResumeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    role_type: str
    provider_key: Optional[str] = None
    model_id: Optional[str] = None
    prompt_version: Optional[str] = None
    content: Dict[str, Any] = Field(default_factory=dict)
    version: int = 1
    status: str
    created_at: datetime


class ResumeTemplateRead(BaseModel):
    key: str
    label: str
    description: str


class TemplatePreference(BaseModel):
    template: str


class CoverLetterGenerateRequest(BaseModel):
    company: str = Field(min_length=1, max_length=250)
    job_title: str = Field(min_length=1, max_length=250)
    job_description: Optional[str] = Field(default=None, max_length=20000)
    job_description_id: Optional[str] = None
    resume_id: Optional[str] = None
    tone: str = "professional"
    provider_id: Optional[str] = None
    model: Optional[str] = None


class CoverLetterContent(NullTolerantModel):
    greeting: str = ""
    paragraphs: List[str] = Field(default_factory=list)
    closing: str = ""
    signature: str = ""


class CoverLetterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company: str
    job_title: str
    body: str
    provider_key: Optional[str] = None
    model_id: Optional[str] = None
    created_at: datetime


class PortfolioGenerateRequest(BaseModel):
    template: str = "minimal"
    title: Optional[str] = None
    tone: str = "professional"
    provider_id: Optional[str] = None
    model: Optional[str] = None


class PortfolioContent(NullTolerantModel):
    hero_headline: str = ""
    hero_subheadline: str = ""
    about: str = ""
    skills: List[str] = Field(default_factory=list)
    project_summaries: List[Dict[str, Any]] = Field(default_factory=list)
    seo_title: str = ""
    seo_description: str = ""


class PortfolioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    template: str
    content: Dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime


class JobAnalyzeRequest(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    description: str = Field(default="", max_length=30000)
    document_id: Optional[str] = None
    job_description_id: Optional[str] = None
    save: bool = True


class JobMatchRequest(BaseModel):
    description: Optional[str] = Field(default=None, max_length=30000)
    job_description_id: Optional[str] = None
    profile_id: Optional[str] = None


class MatchResult(BaseModel):
    match_score: int
    matched_skills: List[str]
    missing_skills: List[str]
    relevant_projects: List[str]
    recommendations: List[str]
    explanation: str
    disclaimer: str = (
        "This is a transparent keyword and requirement overlap analysis, not an ATS score, "
        "and it does not predict interview outcomes."
    )


class GenerationHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_type: str
    asset_id: Optional[str] = None
    provider_key: Optional[str] = None
    model_id: Optional[str] = None
    status: str
    latency_ms: Optional[int] = None
    created_at: datetime
