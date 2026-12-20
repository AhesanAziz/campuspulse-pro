import os
import uuid

os.environ.setdefault(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://campuspulse:campuspulse@localhost:5432/campuspulse_test",
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["ENQUEUE_JOBS"] = "false"
os.environ["EMBEDDING_BACKEND"] = "hashing"
# Thresholds tuned for the hashing backend by ml.evaluate.
os.environ["DUP_THRESHOLD_SAME_LOCATION"] = "0.2"
os.environ["DUP_THRESHOLD_SAME_BUILDING"] = "0.6"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ["MODEL_DIR"] = "/tmp/campuspulse-test-models"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.db import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture(autouse=True)
async def clean_db():
    yield
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE tenants RESTART IDENTITY CASCADE"))


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


class Campus:
    """Helper that creates a tenant and hands out tokens for each role."""

    def __init__(self, client: AsyncClient, slug: str):
        self.client = client
        self.slug = slug
        self.tokens: dict[str, str] = {}

    async def setup(self) -> "Campus":
        r = await self.client.post(
            "/api/v1/auth/tenants",
            json={
                "tenant_slug": self.slug,
                "tenant_name": f"{self.slug} University",
                "admin_email": f"admin@{self.slug}.edu",
                "admin_name": "Admin",
                "admin_password": "admin-pass-123",
            },
        )
        assert r.status_code == 201, r.text
        self.tenant_id = r.json()["id"]
        self.tokens["admin"] = await self.login(f"admin@{self.slug}.edu", "admin-pass-123")
        for role in ("staff", "supervisor"):
            await self.add_user(role)
        r = await self.client.post(
            "/api/v1/auth/signup",
            json={
                "tenant_slug": self.slug,
                "email": f"student@{self.slug}.edu",
                "full_name": "Student",
                "password": "student-pass-123",
            },
        )
        assert r.status_code == 201, r.text
        self.tokens["student"] = r.json()["access_token"]
        return self

    async def add_user(self, role: str, name: str | None = None) -> dict:
        email = f"{name or role}@{self.slug}.edu"
        r = await self.client.post(
            "/api/v1/users",
            json={"email": email, "full_name": role, "password": "pass-1234", "role": role},
            headers=self.h("admin"),
        )
        assert r.status_code == 201, r.text
        self.tokens.setdefault(role, await self.login(email, "pass-1234"))
        return r.json()

    async def login(self, email: str, password: str) -> str:
        r = await self.client.post(
            "/api/v1/auth/token",
            data={"username": email, "password": password, "tenant_slug": self.slug},
        )
        assert r.status_code == 200, r.text
        return r.json()["access_token"]

    def h(self, role: str) -> dict:
        return {"Authorization": f"Bearer {self.tokens[role]}"}

    async def location(self) -> dict:
        r = await self.client.post(
            "/api/v1/buildings", json={"code": "LIB", "name": "Library"}, headers=self.h("admin")
        )
        assert r.status_code == 201, r.text
        r = await self.client.post(
            f"/api/v1/buildings/{r.json()['id']}/locations",
            json={"name": "2nd floor washroom", "floor": "2"},
            headers=self.h("admin"),
        )
        assert r.status_code == 201, r.text
        return r.json()

    async def report(self, location_id: int, role: str = "student", **extra) -> dict:
        body = {"location_id": location_id, "title": "Leaking tap", "description": "Water on floor"}
        r = await self.client.post("/api/v1/reports", json=body | extra, headers=self.h(role))
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture
async def campus(client) -> Campus:
    return await Campus(client, f"c{uuid.uuid4().hex[:8]}").setup()


@pytest.fixture
async def other_campus(client) -> Campus:
    return await Campus(client, f"o{uuid.uuid4().hex[:8]}").setup()
