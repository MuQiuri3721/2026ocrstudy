import json
import logging
import time

import redis

from app.core.callback import post_callback
from app.core.config import settings
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

STAGES = ["PARSING", "RETRIEVING", "GENERATING", "SUCCEEDED"]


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


def _notify(payload: dict, status: str, stage: str, progress: int, error_msg: str | None = None) -> None:
    post_callback(
        {
            "taskNo": payload.get("taskNo"),
            "status": status,
            "stage": stage,
            "progress": progress,
            "errorMsg": error_msg,
        },
        trace_id=payload.get("traceId"),
    )


@celery_app.task(name="tasks.run_vision", bind=True, max_retries=3)
def run_vision(self, payload: dict) -> dict:
    """视觉阶段占位实现：第 2 周替换为 OpenCV + OCR 管线。"""
    task_no = payload["taskNo"]
    try:
        for idx, stage in enumerate(STAGES):
            progress = (idx + 1) * 25
            _write_status(task_no, status=stage, stage=stage, progress=progress)
            _notify(payload, stage, stage, progress)
            time.sleep(0.2)
        logger.info("vision pipeline done: %s", task_no)
        return {"taskNo": task_no, "status": "SUCCEEDED"}
    except Exception as exc:  # pragma: no cover - 骨架阶段仅兜底
        _write_status(task_no, status="FAILED", stage="FAILED", errorMsg=str(exc))
        _notify(payload, "FAILED", "FAILED", 0, str(exc))
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)


@celery_app.task(name="tasks.run_agent", bind=True, max_retries=3)
def run_agent(self, payload: dict) -> dict:
    """生成阶段占位实现：第 3 周替换为检索 + 双校验。"""
    task_no = payload["taskNo"]
    try:
        for idx, stage in enumerate(["RETRIEVING", "GENERATING", "SUCCEEDED"]):
            progress = 60 + (idx + 1) * 13
            _write_status(task_no, status=stage, stage=stage, progress=min(progress, 100))
            _notify(payload, stage, stage, min(progress, 100))
            time.sleep(0.2)
        logger.info("agent pipeline done: %s", task_no)
        return {"taskNo": task_no, "status": "SUCCEEDED"}
    except Exception as exc:  # pragma: no cover
        _write_status(task_no, status="FAILED", stage="FAILED", errorMsg=str(exc))
        _notify(payload, "FAILED", "FAILED", 0, str(exc))
        raise self.retry(exc=exc, countdown=2 ** self.request.retries)
