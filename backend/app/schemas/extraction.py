"""Schemas for document extraction and job descriptions."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class ExtractedEducation(BaseModel):
    institution: str = ""
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    grade: Optional[str] = None
    location: Optional[str] = None
    details: Optional[str] = None


class ExtractedExperience(BaseModel):
    kind: str = "work"
    company: str = ""
    title: str = ""
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    description: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class ExtractedProject(BaseModel):
    name: str = ""
    role: Optional[str] = None
    description: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    link: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class ExtractedCertification(BaseModel):
    name: str = ""
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    credential_id: Optional[str] = None
    link: Optional[str] = None


class ExtractedResume(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio_url: Optional[str] = None
    headline: Optional[str] = None
    summary: Optional[str] = None
    career_objective: Optional[str] = None
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education: List[ExtractedEducation] = Field(default_factory=list)
    experiences: List[ExtractedExperience] = Field(default_factory=list)
    projects: List[ExtractedProject] = Field(default_factory=list)
    certifications: List[ExtractedCertification] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    workshops_presentations: List[str] = Field(default_factory=list)
    extracurricular: List[str] = Field(default_factory=list)
    target_roles: List[str] = Field(default_factory=list)
    experience_level: Optional[str] = None
    confidence: float = 0.0


class JobAnalysis(BaseModel):
    role_summary: str = ""
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    experience_requirements: str = ""
    keywords: List[str] = Field(default_factory=list)
    seniority: Optional[str] = None
    education_requirements: Optional[str] = None

    # Categorised view of the same posting (Module 3).
    mandatory_requirements: List[str] = Field(default_factory=list)
    preferred_requirements: List[str] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    experience: List[str] = Field(default_factory=list)


EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "full_name": {"type": ["string", "null"]},
        "email": {"type": ["string", "null"]},
        "phone": {"type": ["string", "null"]},
        "location": {"type": ["string", "null"]},
        "linkedin": {"type": ["string", "null"]},
        "github": {"type": ["string", "null"]},
        "portfolio_url": {"type": ["string", "null"]},
        "headline": {"type": ["string", "null"]},
        "summary": {"type": ["string", "null"]},
        "career_objective": {"type": ["string", "null"]},
        "technical_skills": {"type": "array", "items": {"type": "string"}},
        "soft_skills": {"type": "array", "items": {"type": "string"}},
        "education": {"type": "array", "items": {"type": "object"}},
        "experiences": {"type": "array", "items": {"type": "object"}},
        "projects": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "role": {"type": ["string", "null"]}, "description": {"type": ["string", "null"]}, "highlights": {"type": "array", "items": {"type": "string"}}, "technologies": {"type": "array", "items": {"type": "string"}}, "link": {"type": ["string", "null"]}, "start_date": {"type": ["string", "null"]}, "end_date": {"type": ["string", "null"]}}}},
        "certifications": {"type": "array", "items": {"type": "object"}},
        "achievements": {"type": "array", "items": {"type": "string"}},
        "workshops_presentations": {"type": "array", "items": {"type": "string"}},
        "extracurricular": {"type": "array", "items": {"type": "string"}},
        "target_roles": {"type": "array", "items": {"type": "string"}},
        "experience_level": {"type": ["string", "null"]},
    },
    "required": ["technical_skills", "education", "experiences", "projects"],
}

JOB_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "role_summary": {"type": "string"},
        "required_skills": {"type": "array", "items": {"type": "string"}},
        "preferred_skills": {"type": "array", "items": {"type": "string"}},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
        "experience_requirements": {"type": "string"},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "seniority": {"type": ["string", "null"]},
        "education_requirements": {"type": ["string", "null"]},
    },
    "required": ["required_skills", "keywords", "responsibilities"],
}
