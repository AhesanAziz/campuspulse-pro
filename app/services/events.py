"""Real-time fan-out: publish report events to Redis, one channel per tenant.

Every API process and worker publishes here; every WebSocket connection
subscribes to its tenant's channel. Redis pub/sub lets this work with several
API replicas, because a message published by any process reaches all of them.
"""

import json
import logging
from typing import Any

from redis.asyncio import Redis

from app.core.config import get_settings

log = logging.getLogger(__name__)
_redis: Redis | None = None


def channel(tenant_id: int) -> str:
    return f"campuspulse:tenant:{tenant_id}"


def get_redis() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


def set_redis(client: Redis | None) -> None:
    """Swap the client (used by tests to plug in fakeredis)."""
    global _redis
    _redis = client


async def publish(tenant_id: int, event_type: str, data: dict[str, Any]) -> None:
    message = json.dumps({"type": event_type, "data": data}, default=str)
    try:
        await get_redis().publish(channel(tenant_id), message)
    except Exception:  # real-time is best effort; never fail the request
        log.exception("could not publish %s for tenant %s", event_type, tenant_id)


def report_payload(report) -> dict[str, Any]:
    from app.schemas import ReportOut  # local import avoids a cycle

    return ReportOut.model_validate(report).model_dump(mode="json")
