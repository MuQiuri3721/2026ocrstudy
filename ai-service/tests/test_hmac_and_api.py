import json
import time

import pytest
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign


class FakeRedis:
    def __init__(self):
        self.store = {}

    def set(self, key, value, ex=None):
        self.store[key] = value

    def get(self, key):
        return self.store.get(key)


@pytest.fixture()
def client(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(internal, "_redis", lambda: fake)
    yield TestClient(app), fake


def signed_headers(body: bytes, timestamp: str | None = None, trace: str = "tr-test"):
    ts = timestamp if timestamp is not None else str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": ts,
        "X-Sign": sign(ts, body),
        "X-Trace-Id": trace,
    }


def payload(mode: str = "full") -> bytes:
    return json.dumps(
        {
            "taskNo": "T-API-001",
            "userId": 1,
            "fileId": 1,
            "subject": "math_high",
            "pageRange": "1-2",
            "filePath": "uploads/2026-12/demo.jpg",
            "traceId": "tr-api-001",
            "mode": mode,
        },
        ensure_ascii=False,
    ).encode("utf-8")


def test_valid_signature_returns_202_and_routes_vision(client, monkeypatch):
    test_client, fake = client
    captured = {}

    class Stub:
        def apply_async(self, args=None, queue=None):
            captured["queue"] = queue

    monkeypatch.setattr(internal, "run_vision", Stub())
    monkeypatch.setattr(internal, "run_agent", Stub())

    body = payload()
    response = test_client.post("/internal/tasks", content=body, headers=signed_headers(body))

    assert response.status_code == 202
    assert captured["queue"] == "vision"
    assert fake.get("task:T-API-001:status") is not None


def test_tampered_body_returns_401(client):
    test_client, _ = client
    body = payload()
    headers = signed_headers(body)
    tampered = body.replace(b"math_high", b"math_low")

    response = test_client.post("/internal/tasks", content=tampered, headers=headers)
    assert response.status_code == 401


def test_expired_timestamp_returns_401(client):
    test_client, _ = client
    body = payload()
    old = str(int(time.time()) - 1000)
    response = test_client.post("/internal/tasks", content=body, headers=signed_headers(body, old))
    assert response.status_code == 401


def test_agent_only_routes_to_agent_queue(client, monkeypatch):
    test_client, _ = client
    captured = {}

    class Stub:
        def apply_async(self, args=None, queue=None):
            captured["queue"] = queue

    monkeypatch.setattr(internal, "run_vision", Stub())
    monkeypatch.setattr(internal, "run_agent", Stub())

    body = payload(mode="agent_only")
    response = test_client.post("/internal/tasks", content=body, headers=signed_headers(body))

    assert response.status_code == 202
    assert captured["queue"] == "agent"


def test_missing_trace_id_returns_400(client):
    test_client, _ = client
    body = payload()
    headers = signed_headers(body)
    headers.pop("X-Trace-Id")

    response = test_client.post("/internal/tasks", content=body, headers=headers)
    assert response.status_code == 400
