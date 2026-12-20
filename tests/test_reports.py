import pytest

from app.models import ReportStatus
from app.services.reports import TRANSITIONS, TransitionError, check_transition


def test_closed_is_terminal():
    assert TRANSITIONS[ReportStatus.closed] == set()
    with pytest.raises(TransitionError):
        check_transition(ReportStatus.closed, ReportStatus.open)


def test_every_status_has_rules():
    assert set(TRANSITIONS) == set(ReportStatus)


async def test_students_see_only_their_reports(client, campus):
    loc = await campus.location()
    mine = await campus.report(loc["id"])
    other = await campus.report(loc["id"], role="staff", title="Broken fan")

    r = await client.get("/api/v1/reports", headers=campus.h("student"))
    assert [x["id"] for x in r.json()] == [mine["id"]]
    r = await client.get(f"/api/v1/reports/{other['id']}", headers=campus.h("student"))
    assert r.status_code == 404

    r = await client.get("/api/v1/reports", headers=campus.h("staff"))
    assert {x["id"] for x in r.json()} == {mine["id"], other["id"]}


async def test_status_workflow_and_audit_log(client, campus):
    loc = await campus.location()
    rep = await campus.report(loc["id"], urgency="high")
    url = f"/api/v1/reports/{rep['id']}/status"

    assert (
        await client.patch(url, json={"status": "acknowledged"}, headers=campus.h("student"))
    ).status_code == 403

    for target in ("acknowledged", "in_progress", "resolved"):
        r = await client.patch(url, json={"status": target}, headers=campus.h("staff"))
        assert r.status_code == 200, r.text
    assert r.json()["resolved_at"] is not None

    r = await client.patch(url, json={"status": "open"}, headers=campus.h("staff"))
    assert r.status_code == 409

    r = await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("student"))
    events = r.json()["events"]
    assert [e["kind"] for e in events] == ["created", "status", "status", "status"]
    assert events[-1]["from_status"] == "in_progress"
    assert events[-1]["to_status"] == "resolved"


async def test_mark_duplicate(client, campus):
    loc = await campus.location()
    first = await campus.report(loc["id"])
    second = await campus.report(loc["id"])
    url = f"/api/v1/reports/{second['id']}/status"

    r = await client.patch(url, json={"status": "duplicate"}, headers=campus.h("staff"))
    assert r.status_code == 422
    r = await client.patch(
        url, json={"status": "duplicate", "duplicate_of_id": first["id"]}, headers=campus.h("staff")
    )
    assert r.json()["duplicate_of_id"] == first["id"]
    r = await client.patch(url, json={"status": "open"}, headers=campus.h("staff"))
    assert r.json()["duplicate_of_id"] is None


async def test_assign_requires_supervisor_and_staff_assignee(client, campus):
    loc = await campus.location()
    rep = await campus.report(loc["id"])
    staff = await campus.add_user("staff", name="tech2")
    url = f"/api/v1/reports/{rep['id']}/assignee"

    r = await client.patch(url, json={"assignee_id": staff["id"]}, headers=campus.h("staff"))
    assert r.status_code == 403
    me = (await client.get("/api/v1/auth/me", headers=campus.h("student"))).json()
    r = await client.patch(url, json={"assignee_id": me["id"]}, headers=campus.h("supervisor"))
    assert r.status_code == 422
    r = await client.patch(url, json={"assignee_id": staff["id"]}, headers=campus.h("supervisor"))
    assert r.json()["assignee_id"] == staff["id"]

    tech = await campus.login(f"tech2@{campus.slug}.edu", "pass-1234")
    r = await client.get(
        "/api/v1/reports?assigned_to_me=true", headers={"Authorization": f"Bearer {tech}"}
    )
    assert [x["id"] for x in r.json()] == [rep["id"]]


async def test_filters_and_validation(client, campus):
    loc = await campus.location()
    await campus.report(loc["id"], urgency="critical")
    await campus.report(loc["id"], urgency="low")
    r = await client.get("/api/v1/reports?urgency=critical", headers=campus.h("staff"))
    assert [x["urgency"] for x in r.json()] == ["critical"]
    r = await client.post(
        "/api/v1/reports",
        json={"location_id": loc["id"], "title": "x", "description": "short"},
        headers=campus.h("student"),
    )
    assert r.status_code == 422
