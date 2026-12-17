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
from app.llm.chat import generate_chat_reply
from app.llm.client import LlmClient
from app.llm.growth_coach import generate_growth_report
from app.llm.profile_insight import generate_profile_insight
from app.llm.socratic import generate_socratic_hint
from app.llm.variant_grader import grade_variant
from app.pipelines.note_vision import recognize_note
from app.pipelines.orchestrator import get_default_pipeline
from app.workers.tasks import run_agent, run_vision

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", tags=["internal"])

VALID_MODES = {"full", "agent_only"}
_INLINE_STATUS: dict[str, dict] = {}
# 内联模式没有 Redis，状态只能放进程内存；长跑进程要限制条目数，否则任务越做越多会一直涨
_INLINE_STATUS_LIMIT = 256


def _remember_status(task_no: str, payload: dict) -> None:
    _INLINE_STATUS[task_no] = payload
    while len(_INLINE_STATUS) > _INLINE_STATUS_LIMIT:
        _INLINE_STATUS.pop(next(iter(_INLINE_STATUS)), None)


def _run_inline(payload: dict, trace_id: str) -> None:
    """无 Redis 模式：后台线程跑离线编排，并用 HMAC 回调 Java。"""
    task_no = payload["taskNo"]

    def emit(stage: str, progress: int) -> None:
        _remember_status(task_no, {"taskNo": task_no, "status": stage, "stage": stage, "progress": progress})
        post_callback(
            {"taskNo": task_no, "status": stage, "stage": stage, "progress": progress,
             "retryCount": payload.get("retryCount", 0), "errorMsg": None},
            trace_id=trace_id,
        )

    try:
        result = get_default_pipeline().run(payload, emit)
        final = "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"
        _remember_status(task_no, {"taskNo": task_no, "status": final, "stage": final,
                                   "progress": 100, "result": result.get("result")})
        post_callback(
            {"taskNo": task_no, "status": final, "stage": final, "progress": 100,
             "retryCount": payload.get("retryCount", 0), "errorMsg": None,
             "result": result.get("result")},
            trace_id=trace_id,
        )
    except Exception as exc:
        logger.exception("inline pipeline failed: %s", task_no)
        reason = str(exc)[:480]
        _remember_status(task_no, {"taskNo": task_no, "status": "FAILED", "stage": "FAILED",
                                   "progress": 0, "errorMsg": reason})
        post_callback(
            {"taskNo": task_no, "status": "FAILED", "stage": "FAILED", "progress": 0,
             "retryCount": payload.get("retryCount", 0), "errorMsg": reason},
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
        _remember_status(task_no, {"taskNo": task_no, "status": "QUEUED", "stage": "QUEUED", "progress": 0})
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

    # 仅在 key 不存在时写入 QUEUED，避免覆盖 Worker 极速抢跑写入的 PARSING
    status_key = f"task:{task_no}:status"
    r = _redis()
    if not r.get(status_key):
        r.set(
            status_key,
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
def query_task(
    task_no: str,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
) -> dict:
    if not verify(x_timestamp, b"", x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    if not x_trace_id:
        raise HTTPException(status_code=400, detail="X-Trace-Id required")
    if settings.inline_exec_mode:
        status = _INLINE_STATUS.get(task_no)
        if not status:
            raise HTTPException(status_code=404, detail="task not found")
        return status
    raw = _redis().get(f"task:{task_no}:status")
    if not raw:
        raise HTTPException(status_code=404, detail="task not found")
    return json.loads(raw)


@router.post("/socratic")
async def socratic_guide(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """苏格拉底式三阶启发引导（HMAC 验签，复用学科分片检索 + 真实 LLM / 离线确定性降级）。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "socratic")

    payload = json.loads(raw)
    stem = str(payload.get("stem") or "").strip()
    if not stem:
        raise HTTPException(status_code=400, detail="stem required")
    subject = str(payload.get("subject") or "math_high").strip() or "math_high"

    pipeline = get_default_pipeline()
    try:
        retrievals = pipeline.search(subject, stem, top_k=4)
    except Exception:
        retrievals = []

    return generate_socratic_hint(
        pipeline.llm,
        stem=stem,
        student_answer=str(payload.get("studentAnswer") or ""),
        error_type=str(payload.get("errorType") or ""),
        kp_name=str(payload.get("kpName") or ""),
        subject=subject,
        step=int(payload.get("step") or 1),
        user_thought=str(payload.get("userThought") or ""),
        retrievals=retrievals,
        prereqs=list(payload.get("prereqs") or []),
        history=list(payload.get("history") or []),
    )


@router.post("/notes/ocr")
async def notes_ocr(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """手写笔记整页识别：分块调用视觉模型，带失控护栏与选项校验。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "notes")

    payload = json.loads(raw)
    file_path = str(payload.get("filePath") or "").strip()
    if not file_path:
        raise HTTPException(status_code=400, detail="filePath required")
    segments = int(payload.get("segments") or 2)
    try:
        result = await recognize_note(file_path, segments_per_page=segments)
    except Exception as exc:  # 外部模型异常不抛 500 堆栈，交由 Java 侧统一提示
        logger.exception("note ocr failed: %s", file_path)
        raise HTTPException(status_code=502, detail=f"note ocr failed: {exc}") from exc
    return {"code": 0, "message": "ok", "data": result, "traceId": x_trace_id or "notes"}


@router.post("/chat")
async def chat(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """学科对话：苏格拉底引导 / 直接讲解两种模式，带分片检索与引用编号校验。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "chat")

    payload = json.loads(raw)
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise HTTPException(status_code=400, detail="messages required")

    mode = str(payload.get("mode") or "direct").strip().lower()
    subject = str(payload.get("subject") or "math_high").strip() or "math_high"
    last_user = ""
    for item in reversed(messages):
        if isinstance(item, dict) and item.get("role") == "user" and item.get("content"):
            last_user = str(item["content"])[:500]
            break

    pipeline = get_default_pipeline()
    retrieval_error: str | None = None
    try:
        retrievals = pipeline.search(subject, last_user or "学科知识", top_k=4)
    except Exception as exc:
        # 检索失败（分片缺失 / 索引未构建 / 向量维度不匹配 / 嵌入模型损坏）属于工程故障，
        # 与「语义未命中、检索到 0 条」是两种完全不同的情况：
        #   · 0 条命中是正常的语义未命中，回复仍受知识卡片编号约束；
        #   · 检索失败会让模型拿不到任何卡片，系统提示退化为「基于学科常识作答」，
        #     此时回复完全不受引用闭合校验约束，三层防幻觉在这条路径上失效。
        # 因此必须留痕并把故障透传给调用方，不能与正常降级混为一谈。
        logger.error("学科对话检索失败 subject=%s: %s", subject, exc, exc_info=True)
        retrievals = []
        retrieval_error = f"{type(exc).__name__}: {exc}"

    return generate_chat_reply(
        pipeline.llm,
        mode=mode,
        messages=messages,
        subject=subject,
        retrievals=retrievals,
        retrieval_error=retrieval_error,
    )


def _profile_llm() -> LlmClient:
    return LlmClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout=settings.llm_timeout_sec,
    )


@router.post("/profile-insight")
async def profile_insight(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """个性化画像导师评语（HMAC 验签，真实 LLM / 离线确定性降级）。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "profile-insight")

    payload = json.loads(raw)
    dimensions = payload.get("dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        raise HTTPException(status_code=400, detail="dimensions required")

    return generate_profile_insight(
        _profile_llm(),
        dimensions=dimensions,
        archetype=payload.get("archetype"),
        error_dna=payload.get("errorDna") or [],
        leverage_targets=payload.get("leverageTargets") or [],
        subject=payload.get("subject"),
    )


@router.post("/grade-variant")
async def grade_variant_answer(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """变式题真批改（HMAC 验签，真实 LLM / 离线确定性评分）。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "grade-variant")

    payload = json.loads(raw)
    stem = str(payload.get("stem") or "").strip()
    user_answer = str(payload.get("userAnswer") or "").strip()
    if not stem:
        raise HTTPException(status_code=400, detail="stem required")
    if not user_answer:
        raise HTTPException(status_code=400, detail="userAnswer required")

    return grade_variant(
        _profile_llm(),
        stem=stem,
        reference_answer=str(payload.get("referenceAnswer") or ""),
        reference_explanation=str(payload.get("referenceExplanation") or ""),
        user_answer=user_answer,
        kp_name=str(payload.get("kpName") or ""),
        subject=payload.get("subject"),
    )


@router.post("/growth-report")
async def growth_report(
    request: Request,
    x_timestamp: str = Header(default="", alias="X-Timestamp"),
    x_sign: str = Header(default="", alias="X-Sign"),
    x_trace_id: str = Header(default="", alias="X-Trace-Id"),
):
    """跨卷成长归因与考前冲刺教练（HMAC 验签，真实 LLM / 离线确定性降级）。"""
    raw = await request.body()
    if not verify(x_timestamp, raw, x_sign):
        raise HTTPException(status_code=401, detail="invalid signature")
    set_trace_id(x_trace_id or "growth-report")

    payload = json.loads(raw)
    exams = payload.get("exams")
    if not isinstance(exams, list):
        raise HTTPException(status_code=400, detail="exams required")

    return generate_growth_report(
        _profile_llm(),
        subject=payload.get("subject"),
        exams=exams,
        conquered_kps=payload.get("conqueredKps") or [],
        recurring_weak_kps=payload.get("recurringWeakKps") or [],
        summary=payload.get("summary") or {},
    )
