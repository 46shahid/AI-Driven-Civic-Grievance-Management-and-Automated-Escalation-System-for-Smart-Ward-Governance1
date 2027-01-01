from datetime import datetime
from pydantic import BaseModel, Field


class ResolveComplaintRequest(BaseModel):
    description: str = Field(min_length=3, max_length=5000)
    evidence_url: str | None = None


class ResolutionOut(BaseModel):
    id: int
    complaint_id: int
    resolved_by: int
    description: str
    evidence_url: str | None
    evidence_check: str | None = None
    created_at: datetime

    class Config:
        from_attributes = True


class ReopenComplaintRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)
