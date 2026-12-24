import asyncio
import json
import logging
import threading

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app.core.callback import post_callback
from app.core.config import settings
from app.core.redis_client import get_redis_client
from app.core.task_state import SupersededTask, TERMINAL, write_task_status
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
from app.pipelines.subject_templates import subject_label
from app.workers.tasks import run_agent, run_vision

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", tags=["internal"])

VALID_MODES = {"full", "agent_only"}
_INLINE_STATUS: dict[str, dict] = {}
# 内联模式没有 Redis，状态只能放进程内存；长跑进程要限制条目数，否则任务越做越多会一直涨
_INLINE_STATUS_LIMIT = 256
_INLINE_STATUS_LOCK = threading.RLock()


def _remember_status(task_no: str, payload: dict, *, register: bool = False) -> bool:
    with _INLINE_STATUS_LOCK:
        current = _INLINE_STATUS.get(task_no)
        retry = int(payload.get("retryCount", 0))
        if current is not None:
            current_retry = int(current.get("retryCount", 0))
            if current_retry > retry or (register and current_retry == retry):
                return False
            if (
                not register
                and current_retry == retry
                and current.get("status") in TERMINAL
            ):
                return False
        _INLINE_STATUS[task_no] = {**payload, "retryCount": retry}
        while len(_INLINE_STATUS) > _INLINE_STATUS_LIMIT:
            _INLINE_STATUS.pop(next(iter(_INLINE_STATUS)), None)
        return True


def _run_inline(payload: dict, trace_id: str) -> None:
    """无 Redis 模式：后台线程跑离线编排，并用 HMAC 回调 Java。"""
    task_no = payload["taskNo"]
    retry = int(payload.get("retryCount", 0))

    def emit(stage: str, progress: int) -> None:
        if not _remember_status(task_no, {"taskNo": task_no, "status": stage, "stage": stage,
                                           "progress": progress, "retryCount": retry}):
            raise SupersededTask(task_no)
        post_callback(
            {"taskNo": task_no, "status": stage, "stage": stage, "progress": progress,
             "retryCount": payload.get("retryCount", 0), "errorMsg": None},
            trace_id=trace_id,
        )

    try:
        result = get_default_pipeline().run(payload, emit)
        explicit_status = result.get("status")
        if explicit_status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
            final = explicit_status
        else:
            final = "SUCCEEDED" if result.get("refused", 0) == 0 else "PARTIAL"
        progress = 0 if final == "FAILED" else 100
        err_msg = result.get("errorMsg") if final == "FAILED" else None
        if not _remember_status(task_no, {"taskNo": task_no, "status": final, "stage": final,
                                          "progress": progress, "errorMsg": err_msg,
                                          "result": result.get("result"), "retryCount": retry}):
            return
        post_callback(
            {"taskNo": task_no, "status": final, "stage": final, "progress": progress,
             "retryCount": payload.get("retryCount", 0), "errorMsg": err_msg,
             "result": result.get("result")},
            trace_id=trace_id,
        )
    except SupersededTask:
        return
    except Exception as exc:
        logger.exception("inline pipeline failed: %s", task_no)
        reason = str(exc)[:480]
        if not _remember_status(task_no, {"taskNo": task_no, "status": "FAILED", "stage": "FAILED",
                                          "progress": 0, "errorMsg": reason, "retryCount": retry}):
            return
        post_callback(
            {"taskNo": task_no, "status": "FAILED", "stage": "FAILED", "progress": 0,
             "retryCount": payload.get("retryCount", 0), "errorMsg": reason},
            trace_id=trace_id,
        )


def _redis():
    return get_redis_client(socket_timeout=3)


def _parse_json_body(raw: bytes) -> dict:
    try:
        payload = json.loads(raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="invalid json body") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="json body must be an object")
    return payload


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

    payload = _parse_json_body(raw)
    task_no = payload.get("taskNo")
    if not task_no:
        raise HTTPException(status_code=400, detail="taskNo required")

    mode = payload.get("mode", "full")
    if mode not in VALID_MODES:
        raise HTTPException(status_code=400, detail=f"mode must be one of {sorted(VALID_MODES)}")

    retry = payload.get("retryCount", 0)
    if isinstance(retry, bool) or not isinstance(retry, int) or retry < 0:
        raise HTTPException(status_code=400, detail="retryCount must be a non-negative integer")
    payload["retryCount"] = retry
    queued = {"taskNo": task_no, "status": "QUEUED", "stage": "QUEUED", "progress": 0,
              "retryCount": retry, "mode": mode, "traceId": x_trace_id}
    if settings.inline_exec_mode:
        if _remember_status(task_no, queued, register=True):
            threading.Thread(target=_run_inline, args=(payload, x_trace_id), daemon=True).start()
        return JSONResponse(status_code=202,
                            content={"taskNo": task_no, "status": "QUEUED", "mode": mode, "inline": True})

    # 先原子注册执行轮次，再入队；新轮次清掉旧结果，旧 worker 后续写入会被 CAS 拒绝。
    def _enqueue() -> None:
        r = _redis()
        try:
            registered = write_task_status(r, task_no, retry, queued, mode="register")
        except Exception as exc:
            logger.exception("redis unavailable on register: %s", task_no)
            raise HTTPException(status_code=503, detail="queue unavailable") from exc
        if registered:
            try:
                if mode == "agent_only":
                    run_agent.apply_async(args=[payload], queue="agent")
                else:
                    run_vision.apply_async(args=[payload], queue="vision")
            except Exception as exc:
                try:
                    write_task_status(r, task_no, retry,
                                      {"status": "FAILED", "stage": "FAILED", "errorMsg": "queue unavailable"})
                except Exception:
                    logger.warning("failed to record enqueue failure in redis: %s", task_no)
                logger.exception("enqueue failed: %s", task_no)
                raise HTTPException(status_code=503, detail="queue unavailable") from exc

    await asyncio.to_thread(_enqueue)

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
        with _INLINE_STATUS_LOCK:
            status = _INLINE_STATUS.get(task_no)
            snapshot = dict(status) if status else None
        if not snapshot:
            raise HTTPException(status_code=404, detail="task not found")
        return snapshot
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

    payload = _parse_json_body(raw)
    stem = str(payload.get("stem") or "").strip()
    if not stem:
        raise HTTPException(status_code=400, detail="stem required")
    subject = str(payload.get("subject") or "math_high").strip() or "math_high"

    try:
        step = int(payload.get("step") if payload.get("step") is not None else 1)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="step must be an integer") from exc
    raw_prereqs = payload.get("prereqs")
    if raw_prereqs is not None and not isinstance(raw_prereqs, list):
        raise HTTPException(status_code=400, detail="prereqs must be a list")
    raw_history = payload.get("history")
    if raw_history is not None and not isinstance(raw_history, list):
        raise HTTPException(status_code=400, detail="history must be a list")

    def _run_socratic() -> dict:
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
            step=step,
            user_thought=str(payload.get("userThought") or ""),
            retrievals=retrievals,
            prereqs=[str(p) for p in (raw_prereqs or [])],
            history=list(raw_history or []),
        )

    return await asyncio.to_thread(_run_socratic)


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

    payload = _parse_json_body(raw)
    file_path = str(payload.get("filePath") or "").strip()
    if not file_path:
        raise HTTPException(status_code=400, detail="filePath required")
    try:
        segments = int(payload.get("segments") if payload.get("segments") is not None else 2)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="segments must be an integer") from exc
    try:
        result = await recognize_note(file_path, segments_per_page=segments)
    except Exception as exc:  # 外部模型异常不抛 500 堆栈，交由 Java 侧统一提示
        logger.exception("note ocr failed: %s", file_path)
        raise HTTPException(status_code=502, detail=f"note ocr failed: {exc}") from exc
    return {"code": 0, "message": "ok", "data": result, "traceId": x_trace_id or "notes"}


_CHAT_SUBJECT_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("物理", "牛顿", "加速度", "磁场", "电场", "安培", "洛伦兹", "简谐", "楞次"), "physics_high"),
    (("化学", "氧化", "还原", "离子", "电解", "平衡常数", "硫酸", "原电池"), "chemistry_high"),
    (("生物", "细胞", "光合", "有丝分裂", "染色体", "基因", "酶", "生态"), "biology_high"),
    (("英语", "语法", "从句", "非谓语", "时态", "倒装", "完形", "阅读理解"), "english_high"),
    (("语文", "文言", "虚词", "古诗", "古文", "修辞", "赤壁赋", "论证"), "chinese_high"),
    (("408", "操作系统", "进程", "线程", "页表", "虚拟内存", "快表", "tcp", "b+树", "二叉树", "栈", "队列"), "cs_408"),
    (("数电", "触发器", "卡诺图", "时序逻辑", "组合逻辑", "门电路"), "digital_circuit"),
    (("模电", "三极管", "运算放大器", "共射", "差分放大"), "analog_circuit"),
    (("线性代数", "矩阵", "特征值", "行列式", "向量组", "秩"), "linear_algebra"),
    (("概率论", "数理统计", "t检验", "t 检验", "卡方检验", "χ2", "极大似然", "矩估计", "置信区间", "中心极限定理", "大数定律", "贝叶斯", "正态分布", "泊松分布", "假设检验", "方差分析", "最小二乘"), "probability_stats"),
    (("离散数学", "谓词逻辑", "命题逻辑", "主析取范式", "主合取范式", "哈斯图", "偏序", "等价关系", "传递闭包", "warshall", "欧拉图", "欧拉回路", "欧拉通路", "哈密顿图", "哈密顿回路", "哈密顿通路", "平面图", "二分图", "图着色", "拉格朗日定理", "陪集", "阿贝尔群", "布尔代数", "容斥原理", "鸽巢原理", "生成函数", "握手定理", "递推关系"), "discrete_math"),
    (("数据库", "关系代数", "bcnf", "范式", "函数依赖", "事务", "acid", "mvcc", "两阶段封锁", "2pl", "脏读", "幻读", "不可重复读", "wal", "聚簇索引", "窗口函数", "sql"), "database_systems"),
    (("软件工程", "uml", "用例图", "时序图", "类图", "敏捷", "scrum", "瀑布模型", "螺旋模型", "关键路径", "高内聚", "低耦合", "solid", "设计模式", "黑盒测试", "白盒测试", "等价类", "边界值", "圈复杂度", "重构", "ci/cd"), "software_engineering"),
    (("高数", "微积分", "无穷级数", "微分方程", "偏导数", "二重积分", "洛必达", "极限", "泰勒", "导数", "不定积分", "定积分", "中值定理", "罗尔", "拉格朗日"), "college_math"),
    (("c语言", "指针", "结构体", "malloc", "递归", "链表", "数组"), "programming"),
)


def _infer_question_subject(question: str) -> str | None:
    lowered = question.lower()
    for keywords, target in _CHAT_SUBJECT_HINTS:
        if any(k in lowered for k in keywords):
            return target
    return None


def _discipline_family(subject_code: str) -> str:
    # 大学课程（高数/线代/大物）与高中课程分片独立，不合并为同一家族，
    # 否则在「高中数学」下问「洛必达法则」会静默跳过跨学科切换提示。
    if subject_code in {
        "college_math",
        "linear_algebra",
        "college_physics",
        "probability_stats",
        "discrete_math",
        "database_systems",
        "software_engineering",
    }:
        return subject_code
    if subject_code.startswith("physics"):
        return "physics"
    if subject_code.startswith("math"):
        return "math"
    if subject_code.startswith("chemistry"):
        return "chemistry"
    if subject_code.startswith("biology"):
        return "biology"
    if subject_code.startswith("english"):
        return "english"
    if subject_code.startswith("chinese"):
        return "chinese"
    return subject_code


def _resolve_chat_subject(raw_subject: str, question: str) -> str:
    """全学段聚合视角（all）不对应单个物理索引，按提问学科线索路由并兜底高中数学。"""
    cleaned = raw_subject.strip()
    if cleaned and cleaned.lower() not in {"all", "default", "any"}:
        return cleaned
    return _infer_question_subject(question) or "math_high"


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

    payload = _parse_json_body(raw)
    messages = payload.get("messages")
    if not isinstance(messages, list) or not messages:
        raise HTTPException(status_code=400, detail="messages required")

    mode = str(payload.get("mode") or "direct").strip().lower()
    effort = str(payload.get("effort") or "").strip().lower() or None
    raw_subject = str(payload.get("subject") or "math_high").strip() or "math_high"
    last_user = ""
    for item in reversed(messages):
        if isinstance(item, dict) and item.get("role") == "user" and item.get("content"):
            last_user = str(item["content"])[:500]
            break

    def _run_chat() -> dict:
        subject = _resolve_chat_subject(raw_subject, last_user)
        pipeline = get_default_pipeline()
        retrieval_error: str | None = None
        try:
            retrievals = pipeline.search(subject, last_user or "学科知识", top_k=4)
        except Exception as exc:
            logger.error("学科对话检索失败 subject=%s: %s", subject, exc, exc_info=True)
            retrievals = []
            retrieval_error = f"{type(exc).__name__}: {exc}"

        res = generate_chat_reply(
            pipeline.llm,
            mode=mode,
            effort=effort,
            messages=messages,
            subject=subject,
            retrievals=retrievals,
            retrieval_error=retrieval_error,
        )
        if raw_subject.strip().lower() not in {"all", "default", "any", ""}:
            inferred = _infer_question_subject(last_user)
            if (
                inferred
                and inferred != subject
                and _discipline_family(inferred) != _discipline_family(subject)
                and isinstance(res.get("reply"), str)
            ):
                res["reply"] = (
                    f"{res['reply']}\n\n"
                    f"> 提示：当前学科视角为「{subject_label(subject)}」，检测到问题偏向「{subject_label(inferred)}」；"
                    "如需对应学科教材卡片，可在左侧切换学科视角。"
                )
        return res

    return await asyncio.to_thread(_run_chat)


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

    payload = _parse_json_body(raw)
    dimensions = payload.get("dimensions")
    if not isinstance(dimensions, list) or not dimensions:
        raise HTTPException(status_code=400, detail="dimensions required")

    return await asyncio.to_thread(
        generate_profile_insight,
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

    payload = _parse_json_body(raw)
    stem = str(payload.get("stem") or "").strip()
    user_answer = str(payload.get("userAnswer") or "").strip()
    if not stem:
        raise HTTPException(status_code=400, detail="stem required")
    if not user_answer:
        raise HTTPException(status_code=400, detail="userAnswer required")

    return await asyncio.to_thread(
        grade_variant,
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

    payload = _parse_json_body(raw)
    exams = payload.get("exams")
    if not isinstance(exams, list):
        raise HTTPException(status_code=400, detail="exams required")

    return await asyncio.to_thread(
        generate_growth_report,
        _profile_llm(),
        subject=payload.get("subject"),
        exams=exams,
        conquered_kps=payload.get("conqueredKps") or [],
        recurring_weak_kps=payload.get("recurringWeakKps") or [],
        summary=payload.get("summary") or {},
    )
