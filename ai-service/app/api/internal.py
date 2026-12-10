import json
import logging
import threading

import redis
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app.core.callback import post_callback
from app.core.config import settings
from app.core.logging import set_trace_id
from app.core.security import verify
from app.pipelines.orchestrator import get_default_pipeline
from app.workers.tasks import run_agent, run_vision

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", tags=["internal"])

VALID_MODES = {"full", "agent_only"}
_INLINE_STATUS: dict[str, dict] = {}


def _run_inline(payload: dict, trace_id: str) -> None:
    """无 Redis 模式：后台线程跑离线编排，并用 HMAC 回调 Java。"""
    task_no = payload["taskNo"]

    def emit(stage: str, progress: int) -> None:
        _INLINE_STATUS[task_no] = {"taskNo": task_no, "status": stage, "stage": stage, "progress": progress}
        post_callback(
            {"taskNo": task_no, "status": stage, "stage": stage, "progress": progress,
             "retryCount": payload.get("retryCount", 0), "errorMsg": None},
            trace_id=trace_id,
        )

    try:
        result = get_default_pipeline().run(payload, emit)
        final = "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"
        _INLINE_STATUS[task_no] = {"taskNo": task_no, "status": final, "stage": final, "progress": 100}
        post_callback(
            {"taskNo": task_no, "status": final, "stage": final, "progress": 100,
             "retryCount": payload.get("retryCount", 0), "errorMsg": None,
             "result": result.get("result")},
            trace_id=trace_id,
        )
    except Exception as exc:
        logger.exception("inline pipeline failed: %s", task_no)
        _INLINE_STATUS[task_no] = {"taskNo": task_no, "status": "FAILED", "stage": "FAILED", "progress": 0}
        post_callback(
            {"taskNo": task_no, "status": "FAILED", "stage": "FAILED", "progress": 0,
             "retryCount": payload.get("retryCount", 0), "errorMsg": str(exc)},
            trace_id=trace_id,
        )


def _redis() -> redis.Redis:
    return redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password or None,
        db=settings.redis_db,
        decode_responses=True,
        socket_timeout=3,
    )


@router.post("/tasks", status_code=202)
async def submit_task(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")

    if not x_trace_id:
        raise HTTPException(status_code=400, detail="X-Trace-Id required")
    set_trace_id(x_trace_id)

    payload = json.loads(raw)
    task_no = payload.get("taskNo")
    if not task_no:
        raise HTTPException(status_code=400, detail="taskNo required")

    mode = payload.get("mode", "full")
    if mode not in VALID_MODES:
        raise HTTPException(status_code=400, detail=f"mode must be one of {sorted(VALID_MODES)}")

    if settings.inline_exec_mode:
        _INLINE_STATUS[task_no] = {"taskNo": task_no, "status": "QUEUED", "stage": "QUEUED", "progress": 0}
        threading.Thread(target=_run_inline, args=(payload, x_trace_id), daemon=True).start()
        logger.info("inline task accepted: %s mode=%s trace=%s", task_no, mode, x_trace_id)
        return JSONResponse(status_code=202,
                            content={"taskNo": task_no, "status": "QUEUED", "mode": mode, "inline": True})

    # 先入队再写状态：入队失败时不会留下假的 QUEUED
    try:
        if mode == "agent_only":
            run_agent.apply_async(args=[payload], queue="agent")
        else:
            run_vision.apply_async(args=[payload], queue="vision")
    except Exception as exc:
        logger.exception("enqueue failed: %s", task_no)
        raise HTTPException(status_code=503, detail=f"queue unavailable: {exc}") from exc

    _redis().set(
        f"task:{task_no}:status",
        json.dumps(
            {
                "taskNo": task_no,
                "status": "QUEUED",
                "stage": "QUEUED",
                "progress": 0,
                "mode": mode,
                "traceId": x_trace_id,
            },
            ensure_ascii=False,
        ),
        ex=7 * 24 * 3600,
    )

    logger.info("task accepted: %s mode=%s trace=%s", task_no, mode, x_trace_id)
    return JSONResponse(status_code=202, content={"taskNo": task_no, "status": "QUEUED", "mode": mode})


@router.get("/tasks/{task_no}")
def query_task(task_no: str) -> dict:
    if settings.inline_exec_mode:
        status = _INLINE_STATUS.get(task_no)
        if not status:
            raise HTTPException(status_code=404, detail="task not found")
        return status
    raw = _redis().get(f"task:{task_no}:status")
    if not raw:
        raise HTTPException(status_code=404, detail="task not found")
    return json.loads(raw)
