"""WebSocket test in its own event loop (Starlette TestClient), so it publishes
with a plain synchronous Redis client instead of the app's async one."""

import json
import threading
import time

import pytest
import redis
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.core.security import Principal, create_access_token
from app.main import app
from app.models import Role
from app.services.events import channel


def publish_soon(tenant_id: int, messages: list[dict]) -> None:
    def run():
        r = redis.Redis.from_url(get_settings().redis_url)
        time.sleep(0.3)
        for m in messages:
            r.publish(channel(tenant_id), json.dumps(m))
        r.close()

    threading.Thread(target=run, daemon=True).start()


def test_staff_sees_everything_students_only_their_own():
    mine = {"type": "report.created", "data": {"id": 1, "reporter_id": 7}}
    other = {"type": "report.created", "data": {"id": 2, "reporter_id": 8}}
    other_tenant = {"type": "report.created", "data": {"id": 3, "reporter_id": 7}}
    student = create_access_token(Principal(7, 900, Role.student))
    staff = create_access_token(Principal(9, 900, Role.staff))

    tc = TestClient(app)  # no lifespan: it would dispose the shared DB engine
    with tc.websocket_connect(f"/api/v1/ws?token={staff}") as ws:
        assert ws.receive_json()["type"] == "hello"
        publish_soon(900, [other])
        assert ws.receive_json()["data"]["id"] == 2

    with tc.websocket_connect(f"/api/v1/ws?token={student}") as ws:
        assert ws.receive_json()["type"] == "hello"
        publish_soon(901, [other_tenant])
        publish_soon(900, [other, mine])
        assert ws.receive_json()["data"]["id"] == 1  # 2 and 3 were filtered out
        ws.send_text("ping")
        assert ws.receive_json()["type"] == "pong"


def test_bad_token_is_rejected():
    tc = TestClient(app)
    with pytest.raises(WebSocketDisconnect):
        with tc.websocket_connect("/api/v1/ws?token=nope") as ws:
            ws.receive_json()
