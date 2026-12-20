from sqlalchemy import func, select

from app.core.db import system_session
from app.models import Report, User
from scripts.seed_demo import CAMPUSES, REPORTS, seed_campus


async def test_seed_is_idempotent():
    for _ in range(2):
        await seed_campus("demo-uni", CAMPUSES["demo-uni"])
    async with system_session() as db:
        assert await db.scalar(select(func.count(Report.id))) == len(REPORTS)
        assert await db.scalar(select(func.count(User.id))) == 4
