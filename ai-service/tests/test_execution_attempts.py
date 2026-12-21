import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.task_state import SupersededTask, write_task_status
from app.workers import tasks
from conftest import MemoryRedis
from test_hmac_and_api import signed_headers


def test_new_attempt_clears_previous_result_and_late_worker_cannot_overwrite():
    redis = MemoryRedis()
    write_task_status(redis, "T", 0, {"status": "SUCCEEDED", "result": {"old": True}})
    assert write_task_status(redis, "T", 1, {"status": "QUEUED"}, mode="register")
    assert not write_task_status(redis, "T", 0, {"status": "FAILED"})
    status = json.loads(redis.get("task:T:status"))
    assert status["retryCount"] == 1
    assert status["status"] == "QUEUED"
    assert "result" not in status


def test_same_attempt_registration_does_not_requeue_or_regress_progress():
    redis = MemoryRedis()
    write_task_status(redis, "T", 1, {"status": "PARSING", "progress": 20})
    assert not write_task_status(redis, "T", 1, {"status": "QUEUED"}, mode="register")
    assert json.loads(redis.get("task:T:status"))["progress"] == 20


@pytest.mark.parametrize("task", [tasks.run_vision, tasks.run_agent])
def test_stale_worker_is_not_run_or_called_back(monkeypatch, task):
    redis = MemoryRedis()
    write_task_status(redis, "T", 2, {"status": "QUEUED"}, mode="register")
    monkeypatch.setattr(tasks, "_redis", lambda: redis)
    monkeypatch.setattr(tasks, "get_default_pipeline", lambda: pytest.fail("stale pipeline must not run"))
    monkeypatch.setattr(tasks, "post_callback", lambda *a, **kw: pytest.fail("stale callback"))
    assert task.run({"taskNo": "T", "retryCount": 1})["status"] == "STALE"


@pytest.mark.parametrize("task", [tasks.run_vision, tasks.run_agent])
def test_running_worker_is_superseded_before_emitting_final_result(monkeypatch, task):
    redis = MemoryRedis()
    callbacks = []
    write_task_status(redis, "T", 0, {"status": "QUEUED"}, mode="register")
    monkeypatch.setattr(tasks, "_redis", lambda: redis)
    monkeypatch.setattr(tasks, "post_callback", lambda body, **kw: callbacks.append(body))

    def pipeline(payload, emit):
        write_task_status(redis, "T", 1, {"status": "QUEUED"}, mode="register")
        emit("GENERATING", 80)
        pytest.fail("superseded worker continued")

    monkeypatch.setattr(tasks, "get_default_pipeline", lambda: SimpleNamespace(run=pipeline))
    assert task.run({"taskNo": "T", "retryCount": 0})["status"] == "STALE"
    assert callbacks == []
    assert json.loads(redis.get("task:T:status"))["retryCount"] == 1


def test_inline_old_worker_cannot_replace_new_attempt(monkeypatch):
    monkeypatch.setattr(internal, "_INLINE_STATUS", {})
    callbacks = []
    internal._remember_status("T", {"status": "QUEUED", "retryCount": 1}, register=True)
    monkeypatch.setattr(internal, "post_callback", lambda body, **kw: callbacks.append(body))
    monkeypatch.setattr(internal, "get_default_pipeline", lambda: SimpleNamespace(
        run=lambda payload, emit: emit("PARSING", 20)))
    internal._run_inline({"taskNo": "T", "retryCount": 0}, "test")
    assert callbacks == []
    assert internal._INLINE_STATUS["T"]["retryCount"] == 1


def test_api_registers_new_attempt_before_enqueue_and_query_returns_version(monkeypatch):
    redis = MemoryRedis()
    write_task_status(redis, "T", 0, {"status": "SUCCEEDED", "result": {"old": True}})
    monkeypatch.setattr(internal, "_redis", lambda: redis)

    def enqueue(**kwargs):
        status = json.loads(redis.get("task:T:status"))
        assert status["retryCount"] == 1 and "result" not in status

    monkeypatch.setattr(internal, "run_agent", SimpleNamespace(apply_async=enqueue))
    body = json.dumps({"taskNo": "T", "mode": "agent_only", "retryCount": 1}).encode()
    client = TestClient(app)
    assert client.post("/internal/tasks", content=body, headers=signed_headers(body)).status_code == 202
    status = client.get("/internal/tasks/T", headers=signed_headers(b"")).json()
    assert status["retryCount"] == 1 and status["status"] == "QUEUED"


def test_duplicate_terminal_delivery_is_not_run(monkeypatch):
    redis = MemoryRedis()
    write_task_status(redis, "T", 0, {"status": "SUCCEEDED", "result": {"done": True}})
    monkeypatch.setattr(tasks, "_redis", lambda: redis)
    monkeypatch.setattr(tasks, "get_default_pipeline", lambda: pytest.fail("duplicate terminal run"))
    assert tasks.run_vision.run({"taskNo": "T"})["status"] == "STALE"
