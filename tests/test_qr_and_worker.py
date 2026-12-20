from app.workers.main import process_report


async def test_qr_png_and_svg(client, campus):
    loc = await campus.location()
    r = await client.get(f"/api/v1/locations/{loc['id']}/qr", headers=campus.h("admin"))
    assert r.headers["content-type"] == "image/png"
    assert r.content.startswith(b"\x89PNG")
    r = await client.get(f"/api/v1/locations/{loc['id']}/qr?fmt=svg", headers=campus.h("admin"))
    assert b"<svg" in r.content


async def test_scan_and_report_without_login(client, campus):
    loc = await campus.location()
    r = await client.get(f"/api/v1/public/locations/{loc['qr_token']}")
    assert r.json() == {
        "tenant_name": f"{campus.slug} University",
        "building_name": "Library",
        "location_name": "2nd floor washroom",
        "floor": "2",
    }
    r = await client.post(
        f"/api/v1/public/locations/{loc['qr_token']}/reports",
        json={"title": "No water", "description": "Taps are dry", "urgency": "high"},
    )
    assert r.status_code == 201
    assert r.json()["reporter_id"] is None
    assert r.json()["location_id"] == loc["id"]

    r = await client.get("/api/v1/reports", headers=campus.h("staff"))
    assert [x["title"] for x in r.json()] == ["No water"]


async def test_unknown_qr(client):
    assert (await client.get("/api/v1/public/locations/nope")).status_code == 404


async def test_worker_logs_pipeline_event(client, campus):
    loc = await campus.location()
    rep = await campus.report(loc["id"])
    assert await process_report({}, campus.tenant_id, rep["id"]) == "ok"
    assert await process_report({}, campus.tenant_id, 999999) == "missing"
    r = await client.get(f"/api/v1/reports/{rep['id']}", headers=campus.h("staff"))
    assert [e["kind"] for e in r.json()["events"]] == ["created", "pipeline"]
