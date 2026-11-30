from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class EducationBase(BaseModel):
    institution: str = Field(min_length=1, max_length=250)
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    grade: Optional[str] = None
    location: Optional[str] = None
    details: Optional[str] = None


class ExperienceBase(BaseModel):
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


class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=250)
    role: Optional[str] = Field(default=None, max_length=160)
    description: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    link: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class CertificationBase(BaseModel):
    name: str = Field(min_length=1, max_length=250)
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    credential_id: Optional[str] = None
    link: Optional[str] = None


class EducationRead(EducationBase):
    model_config = ConfigDict(from_attributes=True)
    id: str


class ExperienceRead(ExperienceBase):
    model_config = ConfigDict(from_attributes=True)
    id: str


class ProjectRead(ProjectBase):
    model_config = ConfigDict(from_attributes=True)
    id: str


class CertificationRead(CertificationBase):
    model_config = ConfigDict(from_attributes=True)
    id: str


class CareerProfileBase(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=50)
    location: Optional[str] = Field(default=None, max_length=200)
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio_url: Optional[str] = None
    social_links: Dict[str, Any] = Field(default_factory=dict)
    headline: Optional[str] = Field(default=None, max_length=250)
    summary: Optional[str] = None
    career_objective: Optional[str] = None
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    workshops_presentations: List[str] = Field(default_factory=list)
    extracurricular: List[str] = Field(default_factory=list)
    target_roles: List[str] = Field(default_factory=list)
    experience_level: Optional[str] = None


class CareerProfileCreate(CareerProfileBase):
    education: List[EducationBase] = Field(default_factory=list)
    experiences: List[ExperienceBase] = Field(default_factory=list)
    projects: List[ProjectBase] = Field(default_factory=list)
    certifications: List[CertificationBase] = Field(default_factory=list)


class CareerProfileUpdate(CareerProfileCreate):
    """Full replacement of the current profile; a new version row is written."""


class CareerProfileRead(CareerProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    version: int
    is_current: bool
    education: List[EducationRead] = Field(default_factory=list)
    experiences: List[ExperienceRead] = Field(default_factory=list)
    projects: List[ProjectRead] = Field(default_factory=list)
    certifications: List[CertificationRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProfileVersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    is_current: bool
    created_at: datetime


class ProfileExport(BaseModel):
    exported_at: datetime
    profile: CareerProfileRead
