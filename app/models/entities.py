import enum
import secrets
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TenantMixin, TimestampMixin

EMBEDDING_DIM = 384  # paraphrase-multilingual-MiniLM-L12-v2


class Role(enum.StrEnum):
    student = "student"
    staff = "staff"
    supervisor = "supervisor"
    admin = "admin"


class ReportStatus(enum.StrEnum):
    open = "open"
    acknowledged = "acknowledged"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"
    duplicate = "duplicate"


class Urgency(enum.StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


def _enum(e: type[enum.Enum], name: str) -> Enum:
    return Enum(e, name=name, values_callable=lambda x: [m.value for m in x])


def new_qr_token() -> str:
    return secrets.token_urlsafe(9)


class Tenant(Base, TimestampMixin):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class User(Base, TenantMixin, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("tenant_id", "email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[Role] = mapped_column(_enum(Role, "user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)


class Building(Base, TenantMixin, TimestampMixin):
    __tablename__ = "buildings"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)

    locations: Mapped[list["Location"]] = relationship(back_populates="building")


class Location(Base, TenantMixin, TimestampMixin):
    """A reportable spot (room, washroom, lab) with its own QR code."""

    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(
        ForeignKey("buildings.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    floor: Mapped[str | None] = mapped_column(String(16))
    qr_token: Mapped[str] = mapped_column(
        String(32), unique=True, nullable=False, default=new_qr_token
    )

    building: Mapped[Building] = relationship(back_populates="locations")


class Report(Base, TenantMixin, TimestampMixin):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    reporter_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str | None] = mapped_column(String(64), index=True)
    urgency: Mapped[Urgency] = mapped_column(
        _enum(Urgency, "report_urgency"), default=Urgency.medium, nullable=False
    )
    status: Mapped[ReportStatus] = mapped_column(
        _enum(ReportStatus, "report_status"),
        default=ReportStatus.open,
        index=True,
        nullable=False,
    )
    duplicate_of_id: Mapped[int | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL")
    )
    duplicate_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )

    # Filled in by the ML worker.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    predicted_category: Mapped[str | None] = mapped_column(String(64))
    predicted_urgency: Mapped[str | None] = mapped_column(String(16))
    ml_confidence: Mapped[float | None] = mapped_column(Float)
    duplicate_score: Mapped[float | None] = mapped_column(Float)
    triaged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # SLA
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    escalation_level: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    location: Mapped[Location] = relationship()
    events: Mapped[list["ReportEvent"]] = relationship(
        back_populates="report", order_by="ReportEvent.id"
    )


class ReportEvent(Base, TenantMixin, TimestampMixin):
    """Append-only audit log of everything that happens to a report."""

    __tablename__ = "report_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), index=True, nullable=False
    )
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str | None] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text)

    report: Mapped[Report] = relationship(back_populates="events")


class SlaPolicy(Base, TenantMixin, TimestampMixin):
    """How long a report may stay unresolved. A row with category NULL is the
    default for that urgency; a row with a category overrides it."""

    __tablename__ = "sla_policies"
    __table_args__ = (UniqueConstraint("tenant_id", "urgency", "category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    urgency: Mapped[Urgency] = mapped_column(_enum(Urgency, "report_urgency"), nullable=False)
    category: Mapped[str | None] = mapped_column(String(64))
    resolve_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
