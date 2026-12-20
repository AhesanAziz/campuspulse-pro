"""Report lifecycle rules, kept out of the HTTP layer so workers can reuse them."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Report, ReportEvent, ReportStatus

S = ReportStatus

# Which status a report may move to from each status.
TRANSITIONS: dict[ReportStatus, set[ReportStatus]] = {
    S.open: {S.acknowledged, S.in_progress, S.duplicate, S.closed},
    S.acknowledged: {S.in_progress, S.duplicate, S.closed},
    S.in_progress: {S.resolved, S.acknowledged},
    S.resolved: {S.closed, S.in_progress},  # reopen if the fix did not hold
    S.duplicate: {S.open},  # undo a wrong merge
    S.closed: set(),
}


class TransitionError(ValueError):
    pass


def check_transition(current: ReportStatus, target: ReportStatus) -> None:
    if target not in TRANSITIONS[current]:
        raise TransitionError(f"Cannot move a report from {current.value} to {target.value}")


def log_event(
    db: AsyncSession,
    report: Report,
    kind: str,
    actor_id: int | None,
    *,
    from_status: ReportStatus | None = None,
    to_status: ReportStatus | None = None,
    note: str | None = None,
) -> ReportEvent:
    event = ReportEvent(
        tenant_id=report.tenant_id,
        report_id=report.id,
        actor_id=actor_id,
        kind=kind,
        from_status=from_status.value if from_status else None,
        to_status=to_status.value if to_status else None,
        note=note,
    )
    db.add(event)
    return event


def apply_status(
    db: AsyncSession,
    report: Report,
    target: ReportStatus,
    actor_id: int | None,
    note: str | None = None,
) -> None:
    check_transition(report.status, target)
    previous = report.status
    report.status = target
    if target == S.resolved:
        report.resolved_at = datetime.now(UTC)
    elif target in (S.in_progress, S.open):
        report.resolved_at = None
    log_event(db, report, "status", actor_id, from_status=previous, to_status=target, note=note)
