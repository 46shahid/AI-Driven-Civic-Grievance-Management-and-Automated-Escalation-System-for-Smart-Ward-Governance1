from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from app.models.complaint import ComplaintStatus, Severity, Priority


class LocationIn(BaseModel):
    latitude: float
    longitude: float
    address: str | None = None

    @field_validator("address")
    @classmethod
    def fits_the_database(cls, value: str | None) -> str | None:
        return value[:300] if value else value  # some map addresses are very long: no reason to refuse the report


class ComplaintCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5)
    category: str = Field(max_length=80)
    severity: Severity = Severity.MEDIUM
    safety_risk: bool = False
    location: LocationIn
    image_url: str | None = Field(None, max_length=500)


class ComplaintUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=200)
    description: str | None = Field(None, min_length=5)
    category: str | None = Field(None, max_length=80)
    severity: Severity | None = None
    safety_risk: bool | None = None


class ComplaintOut(BaseModel):
    id: int
    citizen_id: int
    title: str
    description: str
    category: str
    severity: Severity
    safety_risk: bool
    priority: Priority | None
    priority_score: float | None
    breach_risk: float | None = None
    breach_risk_method: str | None = None
    status: ComplaintStatus
    department_id: int | None
    ward_id: int | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None

    class Config:
        from_attributes = True


class ComplaintPage(BaseModel):
    items: list[ComplaintOut]
    total: int              # matches in the chosen view, on all pages
    counts: dict[str, int]  # matches in every view


class StatusUpdateRequest(BaseModel):
    status: ComplaintStatus
    description: str | None = None


class AnalyzeImageRequest(BaseModel):
    image_url: str
    description: str | None = None


class GenerateComplaintRequest(BaseModel):
    citizen_description: str
    category: str
    severity: str
    safety_risk: bool
    address: str | None = None
