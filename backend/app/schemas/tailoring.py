"""Contracts for the approval-gated tailoring flow."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.generation import ResumeRead


class TailorPlanRequest(BaseModel):
    job_title: Optional[str] = None
    company: Optional[str] = None
    job_description: Optional[str] = Field(default=None, max_length=20000)
    job_description_id: Optional[str] = None
    role_type: str = "software_engineer"
    template: Optional[str] = None
    provider_id: Optional[str] = None
    model: Optional[str] = None


class TailorSection(BaseModel):
    id: str
    label: str
    original: Any = None
    proposed: Any = None
    changed: bool = False
    detail: Optional[Dict[str, Any]] = None


class TailorProposalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: str
    title: str
    job_description_id: Optional[str] = None
    sections: List[TailorSection] = Field(default_factory=list)
    removed_items: List[str] = Field(default_factory=list)
    disclaimer: str = (
        "Nothing is saved until you approve it. Rejected sections keep your original wording."
    )


class TailorDecision(BaseModel):
    id: str
    approved: bool = False
    edited_text: Optional[str] = None


class TailorApproveRequest(BaseModel):
    decisions: List[TailorDecision] = Field(default_factory=list)
    template: Optional[str] = None


class TailorApproveResponse(BaseModel):
    proposal_id: str
    status: str
    approved_sections: List[str] = Field(default_factory=list)
    kept_sections: List[str] = Field(default_factory=list)
    resume: Optional[ResumeRead] = None
