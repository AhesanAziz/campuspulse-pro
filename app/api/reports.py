from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import ROLE_RANK, CurrentPrincipal, StaffPrincipal, SupervisorPrincipal, TenantDB
from app.core.security import Principal
from app.models import Location, Report, ReportStatus, Role, Urgency, User
from app.schemas import (
    AssignRequest,
    ReportCreate,
    ReportDetail,
    ReportOut,
    SimilarReport,
    StatusUpdate,
)
from app.services import events, jobs
from app.services.reports import (
    TransitionError,
    apply_status,
    log_event,
    mark_duplicate,
    unmark_duplicate,
)
from app.services.sla import assign_deadline
from app.services.triage import similar_reports

router = APIRouter(prefix="/reports", tags=["reports"])


def _is_staff(principal: Principal) -> bool:
    return ROLE_RANK[principal.role] >= ROLE_RANK[Role.staff]


async def _get_visible(db, principal: Principal, report_id: int, detail: bool = False) -> Report:
    query = select(Report).where(Report.id == report_id)
    if detail:
        query = query.options(selectinload(Report.events))
    report = await db.scalar(query)
    # Students only see their own reports. 404 rather than 403 so ids don't leak.
    if report is None or (not _is_staff(principal) and report.reporter_id != principal.user_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found")
    return report


@router.post("", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
async def create_report(body: ReportCreate, principal: CurrentPrincipal, db: TenantDB):
    if await db.get(Location, body.location_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Location not found")
    report = Report(
        tenant_id=principal.tenant_id,
        reporter_id=principal.user_id,
        **body.model_dump(),
    )
    db.add(report)
    await db.flush()
    await assign_deadline(db, report)
    log_event(db, report, "created", principal.user_id, to_status=report.status)
    await db.flush()
    await db.commit()  # make it visible to the worker before enqueueing
    await jobs.enqueue("process_report", principal.tenant_id, report.id)
    await events.publish(principal.tenant_id, "report.created", events.report_payload(report))
    return report


@router.get("", response_model=list[ReportOut])
async def list_reports(
    principal: CurrentPrincipal,
    db: TenantDB,
    status_: ReportStatus | None = Query(default=None, alias="status"),
    urgency: Urgency | None = None,
    location_id: int | None = None,
    assigned_to_me: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    query = select(Report).order_by(Report.created_at.desc(), Report.id.desc())
    if not _is_staff(principal):
        query = query.where(Report.reporter_id == principal.user_id)
    if status_ is not None:
        query = query.where(Report.status == status_)
    if urgency is not None:
        query = query.where(Report.urgency == urgency)
    if location_id is not None:
        query = query.where(Report.location_id == location_id)
    if assigned_to_me:
        query = query.where(Report.assignee_id == principal.user_id)
    return list(await db.scalars(query.limit(limit).offset(offset)))


@router.get("/{report_id}", response_model=ReportDetail)
async def get_report(report_id: int, principal: CurrentPrincipal, db: TenantDB):
    return await _get_visible(db, principal, report_id, detail=True)


@router.patch("/{report_id}/status", response_model=ReportOut)
async def update_status(
    report_id: int, body: StatusUpdate, principal: StaffPrincipal, db: TenantDB
):
    report = await _get_visible(db, principal, report_id)
    try:
        if body.status == ReportStatus.duplicate:
            if body.duplicate_of_id is None or body.duplicate_of_id == report.id:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "duplicate_of_id must name another report",
                )
            original = await db.get(Report, body.duplicate_of_id)
            if original is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Original report not found")
            await mark_duplicate(db, report, original, principal.user_id, body.note)
        else:
            was_duplicate = report.status == ReportStatus.duplicate
            apply_status(db, report, body.status, principal.user_id, body.note)
            if was_duplicate:
                await unmark_duplicate(db, report, principal.user_id)
    except TransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await db.flush()
    await events.publish(principal.tenant_id, "report.updated", events.report_payload(report))
    return report


@router.patch("/{report_id}/assignee", response_model=ReportOut)
async def assign(report_id: int, body: AssignRequest, principal: SupervisorPrincipal, db: TenantDB):
    report = await _get_visible(db, principal, report_id)
    if body.assignee_id is not None:
        assignee = await db.get(User, body.assignee_id)
        if assignee is None or ROLE_RANK[assignee.role] < ROLE_RANK[Role.staff]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Assignee must be staff")
    report.assignee_id = body.assignee_id
    log_event(db, report, "assigned", principal.user_id, note=f"assignee={body.assignee_id}")
    await db.flush()
    await events.publish(principal.tenant_id, "report.updated", events.report_payload(report))
    return report


@router.get("/{report_id}/similar", response_model=list[SimilarReport])
async def similar(report_id: int, principal: StaffPrincipal, db: TenantDB):
    """Nearest reports in the same building (vector search), for manual merging."""
    report = await _get_visible(db, principal, report_id)
    if report.embedding is None:
        return []
    location = await db.get(Location, report.location_id)
    rows = await similar_reports(db, report, location.building_id, limit=5)
    return [
        SimilarReport(
            report=ReportOut.model_validate(other),
            similarity=round(1.0 - float(dist), 4),
            same_location=loc_id == report.location_id,
        )
        for other, loc_id, dist in rows
    ]
