"""Arq worker. Run with: arq app.workers.main.WorkerSettings

* process_report: the ML triage pipeline for each new report
* check_slas: every minute, escalate reports that missed their deadline
"""

import asyncio
import logging

from arq import cron

from app.core.db import system_session
from app.ml.embeddings import get_embedder
from app.ml.model_store import get_classifier
from app.services.jobs import redis_settings
from app.services.sla import broadcast_escalations, escalate_overdue
from app.services.triage import triage_report

log = logging.getLogger(__name__)


async def process_report(ctx: dict, tenant_id: int, report_id: int) -> str:
    result = await triage_report(tenant_id, report_id)
    log.info("report %s (tenant %s): %s", report_id, tenant_id, result)
    return result.status


async def check_slas(ctx: dict) -> int:
    # SLA checks span every tenant, so this is one of the few RLS-bypassing paths.
    async with system_session() as db:
        changed = await escalate_overdue(db)
    await broadcast_escalations(changed)
    if changed:
        log.info("escalated %d reports", len(changed))
    return len(changed)


async def startup(ctx: dict) -> None:
    # Load the embedding model and classifier once, before the first job.
    await asyncio.to_thread(get_embedder)
    await asyncio.to_thread(get_classifier)


class WorkerSettings:
    functions = [process_report]
    cron_jobs = [cron(check_slas, second=0, run_at_startup=True)]
    on_startup = startup
    redis_settings = redis_settings()
    max_tries = 3
