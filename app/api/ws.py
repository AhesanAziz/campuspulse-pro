"""Live updates: GET /api/v1/ws?token=<JWT> upgrades to a WebSocket.

Staff and above receive every event of their campus. Students receive only
events about reports they filed. Messages are JSON: {"type": ..., "data": ...}.
"""

import asyncio
import contextlib
import json

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from redis.asyncio import Redis

from app.api.deps import ROLE_RANK
from app.core.config import get_settings
from app.core.security import Principal, decode_access_token
from app.models import Role
from app.services import events

router = APIRouter(tags=["realtime"])


def visible_to(principal: Principal, message: dict) -> bool:
    if ROLE_RANK[principal.role] >= ROLE_RANK[Role.staff]:
        return True
    data = message.get("data") or {}
    report = data.get("report", data)
    return report.get("reporter_id") == principal.user_id


@router.websocket("/ws")
async def live(websocket: WebSocket, token: str):
    try:
        principal = decode_access_token(token)
    except (jwt.PyJWTError, ValueError, KeyError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    # A dedicated connection per socket: pub/sub connections can't be shared.
    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    pubsub = redis.pubsub()
    await pubsub.subscribe(events.channel(principal.tenant_id))
    await websocket.send_json({"type": "hello", "data": {"role": principal.role.value}})

    async def forward() -> None:
        async for raw in pubsub.listen():
            if raw.get("type") != "message":
                continue
            message = json.loads(raw["data"])
            if visible_to(principal, message):
                await websocket.send_json(message)

    sender = asyncio.create_task(forward())
    try:
        while True:  # we only read to notice the client going away (or pings)
            text = await websocket.receive_text()
            if text == "ping":
                await websocket.send_json({"type": "pong", "data": {}})
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await sender
        await pubsub.unsubscribe()
        await pubsub.aclose()
        await redis.aclose()
