async def test_health(client):
    assert (await client.get("/healthz")).json() == {"status": "ok"}
    assert (await client.get("/readyz")).json() == {"status": "ready"}


async def test_tenant_slug_is_unique(client, campus):
    r = await client.post(
        "/api/v1/auth/tenants",
        json={
            "tenant_slug": campus.slug,
            "tenant_name": "Copy",
            "admin_email": "x@y.edu",
            "admin_name": "X",
            "admin_password": "password-123",
        },
    )
    assert r.status_code == 409


async def test_me_returns_role(client, campus):
    for role in ("admin", "staff", "supervisor", "student"):
        r = await client.get("/api/v1/auth/me", headers=campus.h(role))
        assert r.status_code == 200
        assert r.json()["role"] == role
        assert r.json()["tenant_id"] == campus.tenant_id


async def test_login_requires_matching_campus(client, campus, other_campus):
    r = await client.post(
        "/api/v1/auth/token",
        data={
            "username": f"admin@{campus.slug}.edu",
            "password": "admin-pass-123",
            "tenant_slug": other_campus.slug,
        },
    )
    assert r.status_code == 401


async def test_wrong_password(client, campus):
    r = await client.post(
        "/api/v1/auth/token",
        data={
            "username": f"admin@{campus.slug}.edu",
            "password": "nope",
            "tenant_slug": campus.slug,
        },
    )
    assert r.status_code == 401


async def test_bad_token_rejected(client):
    r = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer junk"})
    assert r.status_code == 401
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_signup_unknown_campus(client):
    r = await client.post(
        "/api/v1/auth/signup",
        json={"tenant_slug": "nope", "email": "a@b.edu", "full_name": "A", "password": "pass-1234"},
    )
    assert r.status_code == 404


async def test_duplicate_email_in_campus(client, campus):
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "tenant_slug": campus.slug,
            "email": f"student@{campus.slug}.edu",
            "full_name": "Again",
            "password": "pass-12345",
        },
    )
    assert r.status_code == 409
