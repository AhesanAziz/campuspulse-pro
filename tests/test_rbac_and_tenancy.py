import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.core.db import tenant_session
from app.models import Building, Report


@pytest.mark.parametrize("role", ["student", "staff", "supervisor"])
async def test_only_admin_manages_places_and_users(client, campus, role):
    r = await client.post(
        "/api/v1/buildings", json={"code": "X", "name": "X"}, headers=campus.h(role)
    )
    assert r.status_code == 403
    r = await client.post(
        "/api/v1/users",
        json={"email": "n@x.edu", "full_name": "N", "password": "pass-1234", "role": "admin"},
        headers=campus.h(role),
    )
    assert r.status_code == 403


async def test_student_cannot_list_users(client, campus):
    assert (await client.get("/api/v1/users", headers=campus.h("student"))).status_code == 403
    r = await client.get("/api/v1/users", headers=campus.h("staff"))
    assert {u["role"] for u in r.json()} == {"admin", "staff", "supervisor", "student"}


async def test_api_never_crosses_tenants(client, campus, other_campus):
    loc = await campus.location()
    report = await campus.report(loc["id"])

    h = other_campus.h("admin")
    assert (await client.get("/api/v1/buildings", headers=h)).json() == []
    assert (await client.get(f"/api/v1/reports/{report['id']}", headers=h)).status_code == 404
    assert (await client.get("/api/v1/reports", headers=h)).json() == []
    r = await client.post(
        f"/api/v1/buildings/{loc['building_id']}/locations", json={"name": "hack"}, headers=h
    )
    assert r.status_code == 404
    r = await client.post(
        "/api/v1/reports",
        json={"location_id": loc["id"], "title": "x" * 5, "description": "y" * 5},
        headers=other_campus.h("student"),
    )
    assert r.status_code == 404


async def test_row_level_security_in_database(campus, other_campus):
    """Even raw queries without a tenant filter only see the scoped tenant."""
    await campus.location()
    loc_b = await other_campus.location()
    await other_campus.report(loc_b["id"])

    async with tenant_session(campus.tenant_id) as db:
        buildings = list(await db.scalars(select(Building)))
        assert [b.tenant_id for b in buildings] == [campus.tenant_id]
        assert list(await db.scalars(select(Report))) == []

    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(campus.tenant_id) as db:
            db.add(Building(tenant_id=other_campus.tenant_id, code="EVIL", name="Evil"))
            await db.flush()
