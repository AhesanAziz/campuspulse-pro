"""Thin wrapper over the Arq queue so request handlers never block on ML work."""

import logging

from arq import ArqRedis, create_pool
from arq.connections import RedisSettings

from app.core.config import get_settings

log = logging.getLogger(__name__)
_pool: ArqRedis | None = None


def redis_settings() -> RedisSettings:
    return RedisSettings.from_dsn(get_settings().redis_url)


async def start() -> None:
    global _pool
    if get_settings().enqueue_jobs:
        _pool = await create_pool(redis_settings())


async def stop() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


async def enqueue(name: str, *args) -> None:
    if _pool is None:
        log.debug("job queue disabled, skipping %s%s", name, args)
        return
    await _pool.enqueue_job(name, *args)
