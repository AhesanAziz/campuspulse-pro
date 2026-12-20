"""Service-level deadlines and escalation.

Each report gets a deadline from its tenant's SLA policy (category-specific
row, else the urgency default, else the built-in default). A worker cron job
checks every minute: a report past its deadline escalates to level 1
(supervisors are alerted); past 150% of its window it escalates to level 2
(admins are alerted). Each step is written to the audit log and broadcast.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Report, ReportStatus, SlaPolicy, Urgency
from app.services import events
from app.services.reports import log_event

DEFAULT_MINUTES = {
    Urgency.critical: 4 * 60,
    Urgency.high: 24 * 60,
    Urgency.medium: 3 * 24 * 60,
    Urgency.low: 7 * 24 * 60,
}
ACTIVE = (ReportStatus.open, ReportStatus.acknowledged, ReportStatus.in_progress)
LEVEL2_FACTOR = 1.5


async def resolve_minutes(db: AsyncSession, urgency: Urgency, category: str | None) -> int:
    rows = (
        await db.scalars(
            select(SlaPolicy).where(
                SlaPolicy.urgency == urgency,
                or_(SlaPolicy.category.is_(None), SlaPolicy.category == category),
            )
        )
    ).all()
    specific = [p for p in rows if p.category is not None and p.category == category]
    default = [p for p in rows if p.category is None]
    if specific:
        return specific[0].resolve_minutes
    if default:
        return default[0].resolve_minutes
    return DEFAULT_MINUTES[urgency]


async def assign_deadline(db: AsyncSession, report: Report) -> None:
    start = report.created_at or datetime.now(UTC)
    minutes = await resolve_minutes(db, report.urgency, report.category)
    report.sla_due_at = start + timedelta(minutes=minutes)


def required_level(report: Report, now: datetime) -> int:
    if report.sla_due_at is None or report.status not in ACTIVE or now < report.sla_due_at:
        return 0
    window = report.sla_due_at - report.created_at
    if now >= report.created_at + window * LEVEL2_FACTOR:
        return 2
    return 1


async def escalate_overdue(db: AsyncSession, now: datetime | None = None) -> list[Report]:
    """Raise escalation levels for overdue reports. Caller owns the transaction."""
    now = now or datetime.now(UTC)
    overdue = await db.scalars(
        select(Report)
        .where(
            Report.status.in_(ACTIVE),
            Report.sla_due_at <= now,
            Report.escalation_level < 2,
        )
        .with_for_update(skip_locked=True)
    )
    changed = []
    for report in overdue:
        level = required_level(report, now)
        if level > report.escalation_level:
            report.escalation_level = level
            report.escalated_at = now
            who = "supervisors" if level == 1 else "admins"
            log_event(db, report, "escalated", None, note=f"SLA breached: level {level}, {who}")
            changed.append(report)
    await db.flush()
    return changed


async def broadcast_escalations(reports: list[Report]) -> None:
    for report in reports:
        await events.publish(
            report.tenant_id,
            "report.escalated",
            {"level": report.escalation_level, "report": events.report_payload(report)},
        )
