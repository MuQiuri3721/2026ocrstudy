import logging

from app.core.callback import post_callback
from app.core.redis_client import get_redis_client
from app.core.task_state import SupersededTask, write_task_status
from app.pipelines.orchestrator import get_default_pipeline
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _redis():
    return get_redis_client(socket_timeout=3)


def _write_status(task_no: str, retry_count: int = 0, **fields) -> bool:
    return write_task_status(_redis(), task_no, retry_count, fields)


def _reset_status(task_no: str, retry_count: int = 0) -> bool:
    return write_task_status(_redis(), task_no, retry_count,
                             {"status": "RUNNING", "stage": "RUNNING", "progress": 0, "errorMsg": None}, mode="begin")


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
        if not _write_status(task_no, payload.get("retryCount", 0), status=stage, stage=stage, progress=progress):
            raise SupersededTask(task_no)
        _notify(payload, stage, stage, progress)

    return emit


def _final_status(result: dict) -> str:
    status = result.get("status")
    if status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
        return status
    return "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"


def _run_pipeline_task(task, payload: dict, label: str) -> dict:
    task_no = payload["taskNo"]
    retry_count = payload.get("retryCount", 0)
    try:
        if not _reset_status(task_no, retry_count):
            return {"taskNo": task_no, "status": "STALE"}
        result = get_default_pipeline().run(payload, _emit(payload))
        final = _final_status(result)
        progress = {"SUCCEEDED": 100, "PARTIAL": 90, "FAILED": 0}[final]
        err_msg = result.get("errorMsg") if final == "FAILED" else None
        if not _write_status(
            task_no,
            retry_count,
            status=final,
            stage=final,
            progress=progress,
            errorMsg=err_msg,
            layout=result.get("layout"),
            questions=result.get("questions"),
            result=result.get("result"),
        ):
            return {"taskNo": task_no, "status": "STALE"}
        _notify(payload, final, final, progress, error_msg=err_msg, result=result.get("result"))
        logger.info("%s pipeline done: %s status=%s", label, task_no, final)
        return {"taskNo": task_no, "status": final, "refused": result.get("refused", 0)}
    except SupersededTask:
        return {"taskNo": task_no, "status": "STALE"}
    except Exception as exc:  # pragma: no cover - 运行期兜底
        if task.request.retries >= task.max_retries:
            if _write_status(task_no, retry_count, status="FAILED", stage="FAILED", errorMsg=str(exc)):
                _notify(payload, "FAILED", "FAILED", 0, str(exc))
            raise
        logger.warning(
            "%s pipeline failed (attempt %d/%d), retrying: %s",
            label,
            task.request.retries + 1,
            task.max_retries,
            exc,
        )
        raise task.retry(exc=exc, countdown=2 ** task.request.retries)


@celery_app.task(name="tasks.run_vision", bind=True, max_retries=3)
def run_vision(self, payload: dict) -> dict:
    """视觉 + 生成完整流水线（mode=full）。"""
    return _run_pipeline_task(self, payload, "vision")


@celery_app.task(name="tasks.run_agent", bind=True, max_retries=3)
def run_agent(self, payload: dict) -> dict:
    """仅重跑检索与生成（mode=agent_only）。"""
    return _run_pipeline_task(self, payload, "agent")
