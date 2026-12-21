"""Exercise the production Celery task lifecycle without a broker or external model."""
import json
from types import SimpleNamespace

import pytest
from celery.exceptions import Retry

from app.workers import tasks


@pytest.fixture
def runtime(monkeypatch):
    store = {}
    callbacks = []
    client = SimpleNamespace(
        get=lambda key: store.get(key),
        set=lambda key, value, **kwargs: store.__setitem__(key, value),
    )
    monkeypatch.setattr(tasks, "_redis", lambda: client)
    monkeypatch.setattr(tasks, "post_callback", lambda body, **kw: callbacks.append(body))
    return store, callbacks


@pytest.mark.parametrize("task", [tasks.run_vision, tasks.run_agent])
@pytest.mark.parametrize("status,refused", [("SUCCEEDED", 0), ("PARTIAL", 0), ("FAILED", 0)])
def test_worker_preserves_pipeline_terminal_status(runtime, monkeypatch, task, status, refused):
    store, callbacks = runtime
    result = {"status": status, "refused": refused, "result": {"questions": []}}
    monkeypatch.setattr(tasks, "get_default_pipeline", lambda: SimpleNamespace(run=lambda *args: result))
    task.push_request(retries=0)
    try:
        actual = task.run({"taskNo": "qa-status", "mode": "full"})
    finally:
        task.pop_request()
    assert actual["status"] == status
    assert json.loads(store["task:qa-status:status"])["status"] == status
    assert callbacks[-1]["status"] == status


@pytest.mark.parametrize("task", [tasks.run_vision, tasks.run_agent])
def test_worker_retries_transient_status_store_failure(monkeypatch, task):
    monkeypatch.setattr(tasks, "_reset_status", lambda _: (_ for _ in ()).throw(ConnectionError("redis down")))
    retries = []

    def retry(**kwargs):
        retries.append(kwargs)
        raise Retry()

    monkeypatch.setattr(task, "retry", retry)
    task.push_request(retries=0)
    try:
        with pytest.raises(Retry):
            task.run({"taskNo": "qa-retry"})
    finally:
        task.pop_request()
    assert retries[0]["countdown"] == 1


@pytest.mark.parametrize("task", [tasks.run_vision, tasks.run_agent])
def test_worker_reports_terminal_failure_and_clears_old_error_on_retry(runtime, monkeypatch, task):
    store, callbacks = runtime
    store["task:qa-failure:status"] = json.dumps({"status": "FAILED", "errorMsg": "old failure"})

    def fail(payload, emit):
        assert json.loads(store["task:qa-failure:status"])["errorMsg"] is None
        emit("PARSING", 20)
        raise ValueError("cannot decode upload")

    monkeypatch.setattr(tasks, "get_default_pipeline", lambda: SimpleNamespace(run=fail))
    task.push_request(retries=task.max_retries)
    try:
        with pytest.raises(ValueError, match="cannot decode upload"):
            task.run({"taskNo": "qa-failure"})
    finally:
        task.pop_request()
    status = json.loads(store["task:qa-failure:status"])
    assert status["status"] == "FAILED"
    assert callbacks[-1]["errorMsg"] == "cannot decode upload"
