from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AtsScoreRequest(BaseModel):
    job_description_id: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=30000)
    resume_id: Optional[str] = None
    document_id: Optional[str] = None
    text: Optional[str] = Field(default=None, max_length=40000)


class AtsScoreResponse(BaseModel):
    overall_score: int
    subscores: Dict[str, Any]
    matched_keywords: List[str]
    missing_keywords: List[str]
    matched_required_skills: List[str]
    missing_required_skills: List[str]
    missing_sections: List[str]
    issues: List[str]
    recommendations: List[str]
    contact: Dict[str, bool]
    methodology: Dict[str, Any]
    disclaimer: str


class AtsCompareRequest(BaseModel):
    job_description_id: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=30000)
    original_resume_id: Optional[str] = None
    original_document_id: Optional[str] = None
    original_text: Optional[str] = Field(default=None, max_length=40000)
    tailored_resume_id: str


class AtsCompareResponse(BaseModel):
    original: Dict[str, Any]
    tailored: Dict[str, Any]
    delta: int
    newly_matched_keywords: List[str]
    lost_keywords: List[str]
    improved_sections: List[str]
    regressed_sections: List[str]
    remaining_gaps: List[str]
    disclaimer: str
