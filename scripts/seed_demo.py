"""Load a demo campus with users, places and realistic reports.

Usage: python -m scripts.seed_demo
Safe to re-run: it skips campuses that already exist. Several reports are
deliberate near-duplicates (some in Bangla) so the Week 2 duplicate detector
has something to find.
"""

import asyncio
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.db import system_session
from app.core.security import hash_password
from app.models import Building, Location, Report, Role, Tenant, Urgency, User
from app.services.reports import log_event

PASSWORD = "demo-pass-123"

CAMPUSES = {
    "demo-uni": {
        "name": "Demo University",
        "buildings": {
            "LIB": ("Central Library", ["Ground floor reading room", "2nd floor washroom"]),
            "H1": ("Hall 1 (Boys)", ["Room 204", "Common room", "3rd floor washroom"]),
            "CSE": ("CSE Building", ["Lab 301", "Lab 302", "Lecture hall A"]),
        },
    },
    "green-hostel": {
        "name": "Green Valley Hostel",
        "buildings": {"A": ("Block A", ["Kitchen", "Laundry room"])},
    },
}

# (location index within campus, title, description, urgency, category)
REPORTS = [
    (
        1,
        "Tap leaking",
        "The tap in the 2nd floor library washroom is leaking non-stop",
        "high",
        "plumbing",
    ),
    (
        1,
        "Water leak in washroom",
        "Water all over the floor near the sinks, library 2nd floor",
        "high",
        "plumbing",
    ),
    (1, "পানি পড়ছে", "লাইব্রেরির দোতলার বাথরুমের কল থেকে অনবরত পানি পড়ছে", "high", "plumbing"),
    (
        2,
        "Fan not working",
        "Ceiling fan in room 204 stopped working since yesterday",
        "medium",
        "electrical",
    ),
    (2, "ফ্যান নষ্ট", "২০৪ নম্বর রুমের ফ্যান চলছে না", "medium", "electrical"),
    (3, "Wi-Fi down", "No internet in the common room, router light is red", "medium", "network"),
    (
        3,
        "No internet in common room",
        "Wi-Fi keeps disconnecting in Hall 1 common room",
        "medium",
        "network",
    ),
    (4, "Broken door lock", "Washroom door on 3rd floor cannot be locked", "medium", "carpentry"),
    (5, "Projector flickering", "Projector in Lab 301 flickers and turns off", "low", "electrical"),
    (6, "AC leaking water", "AC in Lab 302 drips water onto the desks", "medium", "hvac"),
    (6, "PCs not booting", "Six computers in Lab 302 do not boot", "high", "it"),
    (
        7,
        "Exposed wire",
        "Exposed electrical wire near the podium in lecture hall A",
        "critical",
        "electrical",
    ),
    (
        0,
        "Lights flickering",
        "Tube lights flicker in the ground floor reading room",
        "low",
        "electrical",
    ),
    (0, "Too hot to study", "Reading room AC not cooling at all", "medium", "hvac"),
]


async def seed_campus(slug: str, spec: dict) -> None:
    async with system_session() as db:
        if await db.scalar(select(Tenant).where(Tenant.slug == slug)):
            print(f"skip {slug}: already exists")
            return
        tenant = Tenant(slug=slug, name=spec["name"])
        db.add(tenant)
        await db.flush()
        tid = tenant.id

        users = {}
        for role in Role:
            user = User(
                tenant_id=tid,
                email=f"{role.value}@{slug}.edu",
                full_name=f"Demo {role.value.title()}",
                password_hash=hash_password(PASSWORD),
                role=role,
            )
            db.add(user)
            users[role] = user

        locations: list[Location] = []
        for code, (name, rooms) in spec["buildings"].items():
            building = Building(tenant_id=tid, code=code, name=name)
            db.add(building)
            await db.flush()
            for room in rooms:
                loc = Location(tenant_id=tid, building_id=building.id, name=room)
                db.add(loc)
                locations.append(loc)
        await db.flush()

        if slug == "demo-uni":
            rng = random.Random(42)
            now = datetime.now(UTC)
            for loc_idx, title, desc, urgency, category in REPORTS:
                report = Report(
                    tenant_id=tid,
                    location_id=locations[loc_idx].id,
                    reporter_id=users[Role.student].id,
                    title=title,
                    description=desc,
                    urgency=Urgency(urgency),
                    category=category,
                    created_at=now - timedelta(hours=rng.randint(1, 72)),
                )
                db.add(report)
                await db.flush()
                log_event(db, report, "created", users[Role.student].id, to_status=report.status)
        print(f"seeded {slug}: {len(locations)} locations, login <role>@{slug}.edu / {PASSWORD}")


async def main() -> None:
    for slug, spec in CAMPUSES.items():
        await seed_campus(slug, spec)


if __name__ == "__main__":
    asyncio.run(main())
