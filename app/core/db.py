"""Database engine, sessions and per-request tenant scoping.

Every tenant-owned table has a row-level security (RLS) policy that compares
``tenant_id`` with the ``app.tenant_id`` setting. ``tenant_session`` sets that
value with ``SET LOCAL`` so it only lives for the current transaction, which
means a query can never see another tenant's rows even if a filter is forgotten.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def _scope(session: AsyncSession, tenant_id: int | None, bypass: bool) -> None:
    if bypass:
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
    if tenant_id is not None:
        await session.execute(
            text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": str(tenant_id)}
        )


@asynccontextmanager
async def tenant_session(tenant_id: int) -> AsyncIterator[AsyncSession]:
    """A transaction that can only read and write rows of one tenant."""
    async with SessionLocal() as session, session.begin():
        await _scope(session, tenant_id, bypass=False)
        yield session


@asynccontextmanager
async def system_session() -> AsyncIterator[AsyncSession]:
    """A transaction that bypasses RLS: only for login, signup and workers."""
    async with SessionLocal() as session, session.begin():
        await _scope(session, None, bypass=True)
        yield session
