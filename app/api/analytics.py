import asyncio
from datetime import UTC, datetime, timedelta

import numpy as np
from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import StaffPrincipal, TenantDB
from app.ml.clustering import cluster_labels, summarise
from app.models import Building, Location, Report
from app.schemas import ClusterOut

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/clusters", response_model=list[ClusterOut])
async def clusters(
    _: StaffPrincipal,
    db: TenantDB,
    days: int = Query(default=30, ge=1, le=365),
    min_cluster_size: int = Query(default=3, ge=2, le=50),
):
    """Recurring problem themes across the campus (HDBSCAN on report embeddings)."""
    since = datetime.now(UTC) - timedelta(days=days)
    rows = (
        await db.execute(
            select(Report, Building.name)
            .join(Location, Location.id == Report.location_id)
            .join(Building, Building.id == Location.building_id)
            .where(Report.embedding.is_not(None), Report.created_at >= since)
            .order_by(Report.id)
        )
    ).all()
    if not rows:
        return []
    vectors = np.array([r.embedding for r, _ in rows], dtype=np.float32)
    labels = await asyncio.to_thread(cluster_labels, vectors, min_cluster_size)
    found = summarise(
        labels, [r.id for r, _ in rows], [r.title for r, _ in rows], [r.category for r, _ in rows]
    )
    building_of = {r.id: b for r, b in rows}
    return [
        ClusterOut(
            label=c.label,
            size=c.size,
            top_category=c.top_category,
            sample_titles=c.sample_titles,
            report_ids=c.member_ids,
            buildings=sorted({building_of[i] for i in c.member_ids}),
        )
        for c in found
    ]
