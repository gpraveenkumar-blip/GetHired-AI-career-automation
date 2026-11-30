"""Contracts for the gap-fix plan and its approval step."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.generation import ResumeRead


class GapSkill(BaseModel):
    skill: str
    source: str = Field(description="required | preferred")
    already_in_profile: bool = False
    evidence: Optional[str] = Field(
        default=None,
        description="Where this skill already appears in the profile, if anywhere.",
    )
    safe_to_claim: bool = Field(
        default=False,
        description="True when the profile already contains evidence for this skill.",
    )


class GapPlan(BaseModel):
    job_description_id: Optional[str] = None
    job_title: Optional[str] = None
    company: Optional[str] = None
    match_score: int
    skills: List[GapSkill] = Field(default_factory=list)
    prioritised_projects: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    explanation: str = ""
    disclaimer: str = (
        "Only approve skills you can defend in an interview. GetHired will not add anything "
        "you do not approve, and it cannot verify skills your profile never mentions."
    )


class GapPlanApplyRequest(BaseModel):
    job_description_id: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=30000)
    job_title: Optional[str] = None
    company: Optional[str] = None
    approved_skills: List[str] = Field(default_factory=list)
    role_type: str = "software_engineer"
    template: Optional[str] = None
    regenerate_resume: bool = True


class GapPlanApplyResult(BaseModel):
    profile_version: int
    added_skills: List[str] = Field(default_factory=list)
    skipped_skills: List[str] = Field(default_factory=list)
    resume: Optional[ResumeRead] = None
