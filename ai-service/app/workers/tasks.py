import json
import logging
import time

import redis

from app.core.callback import post_callback
from app.core.config import settings
from app.pipelines.orchestrator import get_default_pipeline
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _redis() -> redis.Redis:
    return redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password or None,
        db=settings.redis_db,
        decode_responses=True,
        socket_timeout=3,
    )


def _write_status(task_no: str, **fields) -> None:
    key = f"task:{task_no}:status"
    client = _redis()
    payload = client.get(key)
    data = json.loads(payload) if payload else {}
    data.update(fields)
    data["updatedAt"] = int(time.time())
    client.set(key, json.dumps(data, ensure_ascii=False), ex=7 * 24 * 3600)


def _notify(payload: dict, status: str, stage: str, progress: int,
            error_msg: str | None = None, result: dict | None = None) -> None:
    body = {
        "taskNo": payload.get("taskNo"),
        "status": status,
        "stage": stage,
        "progress": progress,
        "retryCount": payload.get("retryCount", 0),
        "errorMsg": error_msg,
    }
    if result is not None:
        body["result"] = result
    post_callback(body, trace_id=payload.get("traceId"))


def _emit(payload: dict):
    task_no = payload["taskNo"]

    def emit(stage: str, progress: int) -> None:
        _write_status(task_no, status=stage, stage=stage, progress=progress)
        _notify(payload, stage, stage, progress)

    return emit


@celery_app.task(name="tasks.run_vision", bind=True, max_retries=3)
def run_vision(self, payload: dict) -> dict:
    """视觉 + 生成完整流水线（mode=full）。"""
    task_no = payload["taskNo"]
    try:
        result = get_default_pipeline().run(payload, _emit(payload))
        final = "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"
        progress = 100 if final == "SUCCEEDED" else 90
        _write_status(task_no, status=final, stage=final, progress=progress,
                      layout=result.get("layout"), questions=result.get("questions"),
                      result=result.get("result"))
        _notify(payload, final, final, progress, result=result.get("result"))
        logger.info("vision pipeline done: %s status=%s", task_no, final)
        return {"taskNo": task_no, "status": final, "refused": result.get("refused", 0)}
    except Exception as exc:  # pragma: no cover - 运行期兜底
        if self.request.retries >= self.max_retries:
            _write_status(task_no, status="FAILED", stage="FAILED", errorMsg=str(exc))
            _notify(payload, "FAILED", "FAILED", 0, str(exc))
            raise
        logger.warning("vision pipeline failed (attempt %d/%d), retrying: %s",
                       self.request.retries + 1, self.max_retries, exc)
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)


@celery_app.task(name="tasks.run_agent", bind=True, max_retries=3)
def run_agent(self, payload: dict) -> dict:
    """仅重跑检索与生成（mode=agent_only）。"""
    task_no = payload["taskNo"]
    try:
        result = get_default_pipeline().run(payload, _emit(payload))
        final = "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"
        _write_status(task_no, status=final, stage=final, progress=100,
                      layout=result.get("layout"), questions=result.get("questions"),
                      result=result.get("result"))
        _notify(payload, final, final, 100, result=result.get("result"))
        logger.info("agent pipeline done: %s status=%s", task_no, final)
        return {"taskNo": task_no, "status": final, "refused": result.get("refused", 0)}
    except Exception as exc:  # pragma: no cover
        if self.request.retries >= self.max_retries:
            _write_status(task_no, status="FAILED", stage="FAILED", errorMsg=str(exc))
            _notify(payload, "FAILED", "FAILED", 0, str(exc))
            raise
        logger.warning("agent pipeline failed (attempt %d/%d), retrying: %s",
                       self.request.retries + 1, self.max_retries, exc)
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
