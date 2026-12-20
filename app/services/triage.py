"""The ML triage pipeline that runs in the worker for every new report.

1. Embed title + description (multilingual sentence embeddings).
2. Predict category and urgency. Fill the category if the reporter left it
   blank, and raise (never lower) urgency when the model is confident.
3. Set the SLA deadline from the final urgency and category.
4. Find the most similar earlier reports in the same building within the time
   window via pgvector, and fold the report into an existing issue if the
   similarity clears the tuned threshold.
5. Broadcast the result to live boards.
"""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import tenant_session
from app.ml.dedup import Candidate, DupThresholds, pick_duplicate
from app.ml.embeddings import get_embedder, report_text
from app.ml.model_store import get_classifier
from app.models import Location, Report, ReportStatus, Urgency
from app.services import events
from app.services.reports import URGENCY_RANK, log_event, mark_duplicate
from app.services.sla import assign_deadline

MIN_URGENCY_CONFIDENCE = 0.5
LOCK_NAMESPACE = 7001  # pg advisory lock key space for triage


@dataclass
class TriageResult:
    status: str
    duplicate_of_id: int | None = None
    similarity: float | None = None


async def similar_reports(db, report: Report, building_id: int, limit: int = 10):
    """Nearest earlier reports in the same building inside the time window."""
    window = timedelta(hours=get_settings().dup_window_hours)
    distance = Report.embedding.cosine_distance(report.embedding)
    query = (
        select(Report, Location.id, distance.label("distance"))
        .join(Location, Location.id == Report.location_id)
        .where(
            Location.building_id == building_id,
            Report.id != report.id,
            Report.embedding.is_not(None),
            Report.embedding_model == report.embedding_model,
            Report.created_at <= report.created_at,
            Report.created_at >= report.created_at - window,
        )
        .order_by(distance)
        .limit(limit)
    )
    return (await db.execute(query)).all()


async def triage_report(tenant_id: int, report_id: int) -> TriageResult:
    settings = get_settings()
    embedder = get_embedder()
    classifier = get_classifier()
    async with tenant_session(tenant_id) as db:
        # One triage at a time per tenant, so two near-simultaneous reports of
        # the same leak always see each other instead of racing past.
        await db.execute(select(func.pg_advisory_xact_lock(LOCK_NAMESPACE, tenant_id)))
        report = await db.get(Report, report_id)
        if report is None:
            return TriageResult("missing")
        location = await db.get(Location, report.location_id)

        text = report_text(report.title, report.description)
        vector = (await asyncio.to_thread(embedder.encode, [text]))[0]
        report.embedding = vector.tolist()
        report.embedding_model = embedder.name

        pred = classifier.predict(vector.reshape(1, -1))[0]
        report.predicted_category = pred.category
        report.predicted_urgency = pred.urgency
        report.ml_confidence = round(pred.category_confidence, 4)
        if report.category is None:
            report.category = pred.category
        if (
            pred.urgency_confidence >= MIN_URGENCY_CONFIDENCE
            and URGENCY_RANK[pred.urgency] > URGENCY_RANK[report.urgency.value]
        ):
            log_event(
                db,
                report,
                "urgency_raised",
                None,
                note=f"model: {report.urgency.value} -> {pred.urgency} "
                f"({pred.urgency_confidence:.0%})",
            )
            report.urgency = Urgency(pred.urgency)
        await assign_deadline(db, report)
        await db.flush()

        result = TriageResult("triaged")
        rows = await similar_reports(db, report, location.building_id)
        candidates = [
            Candidate(
                other.id,
                1.0 - float(dist),
                loc_id == report.location_id,
                other.category == report.category,
            )
            for other, loc_id, dist in rows
        ]
        if candidates:
            report.duplicate_score = round(max(c.similarity for c in candidates), 4)
        thresholds = DupThresholds(
            settings.dup_threshold_same_location, settings.dup_threshold_same_building
        )
        pick = pick_duplicate(candidates, thresholds)
        merged_into = None
        if pick is not None and report.status == ReportStatus.open:
            original = next(o for o, _, _ in rows if o.id == pick.report_id)
            merged_into = await mark_duplicate(
                db,
                report,
                original,
                None,
                note=f"auto-merged: similarity {pick.similarity:.2f}",
            )
            result = TriageResult("duplicate", merged_into.id, round(pick.similarity, 4))

        report.triaged_at = datetime.now(UTC)
        log_event(
            db, report, "triaged", None, note=f"{pred.category} ({pred.category_confidence:.0%})"
        )
        await db.flush()
        payload = events.report_payload(report)
        merged_payload = events.report_payload(merged_into) if merged_into else None

    await events.publish(tenant_id, "report.triaged", {"report": payload})
    if merged_payload:
        await events.publish(
            tenant_id, "report.merged", {"report": payload, "into": merged_payload}
        )
    return result
