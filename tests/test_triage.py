import json
from datetime import datetime, timedelta

import pytest
from redis.asyncio import Redis
from sqlalchemy import update

from app.core.config import get_settings
from app.core.db import system_session
from app.models import Report
from app.services import events
from app.workers.main import check_slas, process_report


async def triage(*reports) -> list[str]:
    return [await process_report({}, r["tenant_id"], r["id"]) for r in reports]


@pytest.fixture
async def place(client, campus):
    """Two rooms in one building, and one room in another building."""
    h = campus.h("admin")
    b1 = (
        await client.post("/api/v1/buildings", json={"code": "H1", "name": "Hall 1"}, headers=h)
    ).json()
    b2 = (
        await client.post("/api/v1/buildings", json={"code": "H2", "name": "Hall 2"}, headers=h)
    ).json()

    async def loc(b, name):
        r = await client.post(
            f"/api/v1/buildings/{b['id']}/locations", json={"name": name}, headers=h
        )
        return r.json()["id"]

    return {
        "r204": await loc(b1, "Room 204"),
        "r315": await loc(b1, "Room 315"),
        "other": await loc(b2, "Room 1"),
    }


async def file(campus, location_id, title, description, **extra):
    report = await campus.report(location_id, title=title, description=description, **extra)
    report["tenant_id"] = campus.tenant_id
    return report


async def test_duplicates_merge_into_first_report(client, campus, place):
    first = await file(
        campus, place["r204"], "Fan not working", "Ceiling fan stopped working since yesterday"
    )
    second = await file(
        campus, place["r204"], "fan not working", "ceiling fan stopped working, please fix"
    )
    elsewhere = await file(
        campus, place["other"], "Fan not working", "Ceiling fan stopped working since yesterday"
    )
    unrelated = await file(campus, place["r204"], "Wi-Fi down", "No internet, router light is red")

    assert await triage(first, second, elsewhere, unrelated) == [
        "triaged",
        "duplicate",
        "triaged",
        "triaged",
    ]
    h = campus.h("staff")
    r1 = (await client.get(f"/api/v1/reports/{first['id']}", headers=h)).json()
    r2 = (await client.get(f"/api/v1/reports/{second['id']}", headers=h)).json()
    assert r2["status"] == "duplicate" and r2["duplicate_of_id"] == first["id"]
    assert r1["duplicate_count"] == 1
    assert "merged" in [e["kind"] for e in r1["events"]]
    assert r2["duplicate_score"] >= get_settings().dup_threshold_same_location

    # Undoing the merge restores both reports.
    r = await client.patch(
        f"/api/v1/reports/{second['id']}/status", json={"status": "open"}, headers=h
    )
    assert r.json()["duplicate_of_id"] is None
    r1 = (await client.get(f"/api/v1/reports/{first['id']}", headers=h)).json()
    assert r1["duplicate_count"] == 0


async def test_triage_fills_category_and_deadline(client, campus, place):
    rep = await file(
        campus, place["r204"], "Tap leaking", "The tap keeps leaking even when fully closed"
    )
    await triage(rep)
    r = (await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("staff"))).json()
    assert r["predicted_category"] == "plumbing"
    assert r["category"] == "plumbing"
    assert r["triaged_at"] is not None and r["sla_due_at"] is not None


async def test_model_raises_urgency_for_safety_issues(client, campus, place):
    rep = await file(
        campus,
        place["r315"],
        "Exposed electrical wire",
        "Live wire is hanging out of the switch board",
        urgency="low",
    )
    await triage(rep)
    r = (await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("staff"))).json()
    assert r["urgency"] == "critical"
    assert "urgency_raised" in [e["kind"] for e in r["events"]]


async def test_similar_endpoint(client, campus, place):
    a = await file(campus, place["r204"], "Tap leaking", "Sink tap dripping nonstop")
    b = await file(
        campus, place["r315"], "Tap leaking badly", "Sink tap dripping nonstop all night"
    )
    await triage(a, b)
    r = await client.get(f"/api/v1/reports/{b['id']}/similar", headers=campus.h("staff"))
    assert r.json()[0]["report"]["id"] == a["id"]
    assert r.json()[0]["same_location"] is False
    r = await client.get(f"/api/v1/reports/{b['id']}/similar", headers=campus.h("student"))
    assert r.status_code == 403


async def test_clusters_group_recurring_problems(client, campus, place):
    texts = [
        ("Fan not working", "Ceiling fan stopped"),
        ("Fan dead", "Ceiling fan stopped working"),
        ("fan broken", "the ceiling fan stopped again"),
        ("Wi-Fi down", "No internet on the WiFi"),
        ("WiFi not working", "No internet on WiFi today"),
        ("wifi down again", "no internet on the wifi"),
    ]
    locs = [place["r204"], place["r315"], place["other"]]
    reps = [await file(campus, locs[i % 3], t, d) for i, (t, d) in enumerate(texts)]
    await triage(*reps)
    r = await client.get("/api/v1/analytics/clusters", headers=campus.h("staff"))
    clusters = r.json()
    assert len(clusters) >= 2
    assert {c["top_category"] for c in clusters} >= {"electrical", "network"}


async def test_sla_escalation_levels(client, campus, place):
    r = await client.put(
        "/api/v1/sla-policies",
        json={"urgency": "high", "category": None, "resolve_minutes": 60},
        headers=campus.h("admin"),
    )
    assert r.status_code == 200
    rep = await file(campus, place["r204"], "Toilet clogged", "Blocked toilet", urgency="high")
    due = datetime.fromisoformat(rep["sla_due_at"])
    created = datetime.fromisoformat(rep["created_at"])
    assert due - created == timedelta(minutes=60)

    # Pretend the report was filed 70 minutes ago: past its deadline.
    async with system_session() as db:
        await db.execute(
            update(Report)
            .where(Report.id == rep["id"])
            .values(
                created_at=Report.created_at - timedelta(minutes=70),
                sla_due_at=Report.sla_due_at - timedelta(minutes=70),
            )
        )
    assert await check_slas({}) == 1
    assert await check_slas({}) == 0  # idempotent
    r = (await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("staff"))).json()
    assert r["escalation_level"] == 1

    async with system_session() as db:
        await db.execute(
            update(Report)
            .where(Report.id == rep["id"])
            .values(
                created_at=Report.created_at - timedelta(minutes=30),
                sla_due_at=Report.sla_due_at - timedelta(minutes=30),
            )
        )
    assert await check_slas({}) == 1
    r = (await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("staff"))).json()
    assert r["escalation_level"] == 2
    assert [e["kind"] for e in r["events"]].count("escalated") == 2

    # Resolved reports never escalate.
    for s in ("in_progress", "resolved"):
        await client.patch(
            f"/api/v1/reports/{rep['id']}/status", json={"status": s}, headers=campus.h("staff")
        )
    assert await check_slas({}) == 0


async def test_only_admin_sets_sla(client, campus):
    body = {"urgency": "low", "resolve_minutes": 10}
    assert (
        await client.put("/api/v1/sla-policies", json=body, headers=campus.h("supervisor"))
    ).status_code == 403
    r = await client.get("/api/v1/sla-policies/defaults", headers=campus.h("staff"))
    assert r.json()["critical"] == 240


async def test_events_are_published(client, campus, place):
    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    pubsub = redis.pubsub()
    await pubsub.subscribe(events.channel(campus.tenant_id))
    await pubsub.get_message(timeout=1)  # subscribe confirmation
    rep = await file(campus, place["r204"], "Lights flickering", "Tube lights keep flickering")
    await triage(rep)
    seen = []
    for _ in range(5):
        msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
        if msg:
            seen.append(json.loads(msg["data"])["type"])
    await pubsub.aclose()
    await redis.aclose()
    assert seen[:2] == ["report.created", "report.triaged"]
