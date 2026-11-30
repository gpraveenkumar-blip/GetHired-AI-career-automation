from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class RequirementRow(BaseModel):
    requirement: str
    category: str
    status: str
    status_label: str
    profile_evidence: Optional[str] = None
    resume_evidence: Optional[str] = None
    recommendation: str


class RequirementTableRequest(BaseModel):
    job_description_id: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=30000)
    resume_id: Optional[str] = None
    document_id: Optional[str] = None


class RequirementTableResponse(BaseModel):
    resume_id: Optional[str] = None
    job_title: Optional[str] = None
    rows: List[RequirementRow] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)
    top_gaps: List[str] = Field(default_factory=list)
    quick_wins: List[str] = Field(default_factory=list)
    match_score: int = 0
    disclaimer: str
