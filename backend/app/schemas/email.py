from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class EmailTemplateRead(BaseModel):
    key: str
    label: str
    audience: str
    subject: str


class EmailGenerateRequest(BaseModel):
    template: str = Field(default="fresher", description="fresher | experienced | follow_up")
    company: str = Field(min_length=1, max_length=250)
    job_title: str = Field(min_length=1, max_length=250)
    job_description: Optional[str] = Field(default=None, max_length=20000)
    job_description_id: Optional[str] = None
    hiring_manager: Optional[str] = Field(default=None, max_length=120)
    source: Optional[str] = Field(default=None, max_length=120,
                                  description="Where the posting was found, e.g. LinkedIn")
    years_experience: Optional[str] = Field(default=None, max_length=40)
    tone: str = "professional"
    provider_id: Optional[str] = None
    model: Optional[str] = None


class EmailRead(BaseModel):
    template: str
    subject: str
    body: str
    provider_key: Optional[str] = None
    model_id: Optional[str] = None
    unfilled_placeholders: List[str] = Field(default_factory=list)


class EmailExportRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=20000)
