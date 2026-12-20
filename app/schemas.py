from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import ReportStatus, Role, Urgency


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- auth ---------------------------------------------------------------
class TenantSignup(BaseModel):
    tenant_slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,62}$")
    tenant_name: str = Field(min_length=2, max_length=200)
    admin_email: EmailStr
    admin_name: str = Field(min_length=1, max_length=200)
    admin_password: str = Field(min_length=8, max_length=128)


class StudentSignup(BaseModel):
    tenant_slug: str
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TenantOut(ORM):
    id: int
    slug: str
    name: str


# --- users --------------------------------------------------------------
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=128)
    role: Role


class UserOut(ORM):
    id: int
    tenant_id: int
    email: str
    full_name: str
    role: Role
    is_active: bool


# --- places -------------------------------------------------------------
class BuildingCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=200)


class BuildingOut(ORM):
    id: int
    code: str
    name: str


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    floor: str | None = Field(default=None, max_length=16)


class LocationOut(ORM):
    id: int
    building_id: int
    name: str
    floor: str | None
    qr_token: str


class PublicLocation(BaseModel):
    tenant_name: str
    building_name: str
    location_name: str
    floor: str | None


# --- reports ------------------------------------------------------------
class ReportCreate(BaseModel):
    location_id: int
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    category: str | None = Field(default=None, max_length=64)
    urgency: Urgency = Urgency.medium


class AnonymousReportCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    urgency: Urgency = Urgency.medium


class StatusUpdate(BaseModel):
    status: ReportStatus
    note: str | None = Field(default=None, max_length=2000)
    duplicate_of_id: int | None = None


class AssignRequest(BaseModel):
    assignee_id: int | None


class ReportEventOut(ORM):
    id: int
    kind: str
    actor_id: int | None
    from_status: str | None
    to_status: str | None
    note: str | None
    created_at: datetime


class ReportOut(ORM):
    id: int
    location_id: int
    reporter_id: int | None
    assignee_id: int | None
    title: str
    description: str
    category: str | None
    urgency: Urgency
    status: ReportStatus
    duplicate_of_id: int | None
    duplicate_count: int
    predicted_category: str | None
    predicted_urgency: str | None
    ml_confidence: float | None
    duplicate_score: float | None
    triaged_at: datetime | None
    sla_due_at: datetime | None
    escalation_level: int
    escalated_at: datetime | None
    resolved_at: datetime | None
    created_at: datetime


class ReportDetail(ReportOut):
    events: list[ReportEventOut]


class SimilarReport(BaseModel):
    report: ReportOut
    similarity: float
    same_location: bool


class ClusterOut(BaseModel):
    label: int
    size: int
    top_category: str | None
    sample_titles: list[str]
    report_ids: list[int]
    buildings: list[str]


class SlaPolicyIn(BaseModel):
    urgency: Urgency
    category: str | None = Field(default=None, max_length=64)
    resolve_minutes: int = Field(ge=1, le=60 * 24 * 90)


class SlaPolicyOut(ORM):
    id: int
    urgency: Urgency
    category: str | None
    resolve_minutes: int
