"""Endpoints reached by scanning a QR code: no login needed."""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.db import system_session, tenant_session
from app.models import Location, Report, Tenant
from app.schemas import AnonymousReportCreate, PublicLocation, ReportOut
from app.services import events, jobs
from app.services.reports import log_event
from app.services.sla import assign_deadline

router = APIRouter(prefix="/public", tags=["public"])


async def _resolve(qr_token: str) -> tuple[Location, Tenant]:
    async with system_session() as db:
        location = await db.scalar(
            select(Location)
            .where(Location.qr_token == qr_token)
            .options(selectinload(Location.building))
        )
        tenant = await db.get(Tenant, location.tenant_id) if location else None
    if location is None or tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown QR code")
    return location, tenant


@router.get("/locations/{qr_token}", response_model=PublicLocation)
async def scan(qr_token: str) -> PublicLocation:
    location, tenant = await _resolve(qr_token)
    return PublicLocation(
        tenant_name=tenant.name,
        building_name=location.building.name,
        location_name=location.name,
        floor=location.floor,
    )


@router.post(
    "/locations/{qr_token}/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED
)
async def report_from_qr(qr_token: str, body: AnonymousReportCreate) -> Report:
    location, tenant = await _resolve(qr_token)
    async with tenant_session(tenant.id) as db:
        report = Report(tenant_id=tenant.id, location_id=location.id, **body.model_dump())
        db.add(report)
        await db.flush()
        await assign_deadline(db, report)
        log_event(db, report, "created", None, to_status=report.status, note="via QR")
        await db.flush()
        payload = events.report_payload(report)
    await jobs.enqueue("process_report", tenant.id, report.id)
    await events.publish(tenant.id, "report.created", payload)
    return report
