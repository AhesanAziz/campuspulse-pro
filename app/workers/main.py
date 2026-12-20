"""Arq worker. Run with: arq app.workers.main.WorkerSettings

Week 1 only records that a report reached the pipeline. Week 2 adds the
embedding, duplicate detection, classification and SLA tasks here.
"""

import logging

from app.core.db import tenant_session
from app.models import Report
from app.services.jobs import redis_settings
from app.services.reports import log_event

log = logging.getLogger(__name__)


async def process_report(ctx: dict, tenant_id: int, report_id: int) -> str:
    async with tenant_session(tenant_id) as db:
        report = await db.get(Report, report_id)
        if report is None:
            return "missing"
        log_event(db, report, "pipeline", None, note="queued for triage")
    log.info("processed report %s for tenant %s", report_id, tenant_id)
    return "ok"


class WorkerSettings:
    functions = [process_report]
    redis_settings = redis_settings()
    max_tries = 3
