from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import ROLE_RANK, CurrentPrincipal, StaffPrincipal, SupervisorPrincipal, TenantDB
from app.core.security import Principal
from app.models import Location, Report, ReportStatus, Role, Urgency, User
from app.schemas import AssignRequest, ReportCreate, ReportDetail, ReportOut, StatusUpdate
from app.services import jobs
from app.services.reports import TransitionError, apply_status, log_event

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
    log_event(db, report, "created", principal.user_id, to_status=report.status)
    await db.flush()
    await jobs.enqueue("process_report", principal.tenant_id, report.id)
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
    if body.status == ReportStatus.duplicate:
        if body.duplicate_of_id is None or body.duplicate_of_id == report.id:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "duplicate_of_id must name another report"
            )
        if await db.get(Report, body.duplicate_of_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Original report not found")
        report.duplicate_of_id = body.duplicate_of_id
    elif report.status == ReportStatus.duplicate:
        report.duplicate_of_id = None
    try:
        apply_status(db, report, body.status, principal.user_id, body.note)
    except TransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await db.flush()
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
    return report
