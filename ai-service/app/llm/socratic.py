"""苏格拉底式三阶启发导师引擎：严禁提前剧透答案，强锚定本学科知识卡片。"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.llm.client import LlmClient, _parse_llm_json
from app.pipelines.subject_templates import subject_label
from app.rag.index_reader import RetrievedChunk

logger = logging.getLogger(__name__)

STEP_META = {
    1: ("审题与前置定位", "指出题干中的关键隐含条件与关联前置概念，提出 1 个引导问题让学生自行发现切入点，严禁给出公式推导或最终答案。"),
    2: ("方法破冰脚手架", "给出适用的核心定理/方法方向与关键公式骨架，留出最关键的一步空位让学生自主补全，仍严禁直接写出最终数值或最终结论。"),
    3: ("核对溯源拆解", "针对学生的思路给予温和精准反馈，给出完整清晰的溯源推理步骤、易错警示，并点明可复用的解题通法。"),
}


def generate_socratic_hint(
    llm: LlmClient,
    *,
    stem: str,
    student_answer: str = "",
    error_type: str = "",
    kp_name: str = "",
    subject: str = "math_high",
    step: int = 1,
    user_thought: str = "",
    retrievals: list[RetrievedChunk] | None = None,
    prereqs: list[str] | None = None,
    history: list[dict] | None = None,
) -> dict[str, Any]:
    """生成苏格拉底三阶启发引导（有真 API Key 走千问/DeepSeek，离线走知识卡确定性降级）。"""
    level = max(1, min(3, int(step or 1)))
    title, rule = STEP_META[level]
    chunks = list(retrievals or [])
    allowed_codes = [c.chunk_code for c in chunks]
    sub_name = subject_label(subject)
    conversation = _normalize_history(history)
    round_count = sum(1 for item in conversation if item["role"] == "assistant") + 1

    if getattr(llm, "mock", True):
        return _deterministic_hint(
            level=level,
            title=title,
            stem=stem,
            student_answer=student_answer,
            error_type=error_type,
            kp_name=kp_name,
            user_thought=user_thought,
            chunks=chunks,
            prereqs=prereqs or [],
            round_count=round_count,
        )

    card_lines = "\n".join(f"[{c.chunk_code}] {c.content[:220]}" for c in chunks[:4]) or "（暂无知识卡片）"
    safe_prereqs = [str(p) for p in prereqs] if isinstance(prereqs, list) else []
    prereq_text = " → ".join(safe_prereqs[:4]) if safe_prereqs else "无"
    prompt = (
        f"你是「知阅启思」{sub_name}学科的苏格拉底式启发导师。\n"
        f"当前阶段：第 {level} 阶「{title}」。规则：{rule}\n"
        f"原题：{stem}\n"
        f"学生原卷作答：{student_answer or '未作答'}\n"
        f"错因标签：{error_type or '待定位'}；核心考点：{kp_name or '本学科知识点'}；先修链：{prereq_text}\n"
        f"学生当前思考/追问：{user_thought or '（学生刚点击请求本阶引导）'}\n"
        f"可用权威知识卡片（只能引用下列编号）：\n{card_lines}\n\n"
        "请严格输出合法 JSON（不含额外说明）：\n"
        '{"guide":"1-2句启发讲解(公式用$...$)","question":"给学生的1个聚焦追问(第3阶可给1句自检问题)",'
        '"focusPoint":"本阶核心突破点(12字以内)","citations":["CHK编号"],"spoilerFree":true}'
    )
    messages = [{"role": item["role"], "content": item["content"]} for item in conversation]
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": llm.model,
        "temperature": 0.3,
        "max_tokens": 700,
        "response_format": {"type": "json_object"},
        "messages": messages,
    }
    headers = {"Authorization": f"Bearer {llm.api_key}"}
    client_kwargs: dict[str, Any] = {"timeout": llm.timeout, "trust_env": False}
    if getattr(llm, "_transport", None) is not None:
        client_kwargs["transport"] = llm._transport
    try:
        with httpx.Client(**client_kwargs) as client:
            resp = client.post(f"{llm.base_url}/chat/completions", json=payload, headers=headers)
            if resp.status_code == 400 and "response_format" in resp.text.lower():
                fallback = {k: v for k, v in payload.items() if k != "response_format"}
                resp = client.post(f"{llm.base_url}/chat/completions", json=fallback, headers=headers)
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
        parsed = _parse_llm_json(raw)
        if not isinstance(parsed, dict):
            raise ValueError("non-dict socratic json")
        guide = str(parsed.get("guide") or "").strip()
        question = str(parsed.get("question") or "").strip()
        if not guide or not question:
            raise ValueError("empty guide or question")
        raw_cites = parsed.get("citations") or []
        if isinstance(raw_cites, str):
            raw_cites = [raw_cites]
        elif not isinstance(raw_cites, list):
            raw_cites = []
        cites = [str(c) for c in raw_cites if str(c) in allowed_codes]
        return {
            "step": level,
            "stepTitle": title,
            "guide": guide,
            "question": question,
            "focusPoint": str(parsed.get("focusPoint") or kp_name or title).strip(),
            "citations": cites,
            "spoilerFree": level < 3,
            "model": llm.model,
            "roundCount": round_count,
        }
    except Exception as exc:
        logger.warning("苏格拉底 LLM 调用降级至确定性知识卡引导: %s", exc)
        return _deterministic_hint(
            level=level,
            title=title,
            stem=stem,
            student_answer=student_answer,
            error_type=error_type,
            kp_name=kp_name,
            user_thought=user_thought,
            chunks=chunks,
            prereqs=prereqs or [],
            round_count=round_count,
        )


def _normalize_history(history: list[dict] | None) -> list[dict]:
    conversation: list[dict] = []
    for item in history or []:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        content = str(item.get("content") or "").strip()
        if role not in {"user", "assistant"} or not content:
            continue
        conversation.append({"role": role, "content": content[:1200]})
    return conversation[-12:]


def _deterministic_hint(
    *,
    level: int,
    title: str,
    stem: str,
    student_answer: str,
    error_type: str,
    kp_name: str,
    user_thought: str,
    chunks: list[RetrievedChunk],
    prereqs: list[str],
    round_count: int = 1,
) -> dict[str, Any]:
    primary = chunks[0] if chunks else None
    cites = [primary.chunk_code] if primary else []
    basis = (primary.content[:110] if primary else f"回顾「{kp_name or '本考点'}」的核心定义与适用前提。")
    safe_prereqs = [str(p) for p in prereqs] if isinstance(prereqs, list) else []
    prereq_hint = f"（关联前置概念：{' → '.join(safe_prereqs[:2])}）" if safe_prereqs else ""
    thought_ack = f"你刚才提到的思路「{user_thought[:36]}」很有价值。" if user_thought else ""
    round_ack = f"我们已连续对话 {round_count} 轮，" if round_count > 1 else ""

    if level == 1:
        guide = (
            f"{round_ack}{thought_ack}先别急着动笔算结果。重新圈出题干中的限定条件与目标量，"
            f"本题易出现「{error_type or '概念混淆'}」{prereq_hint}。核对原卷作答「{student_answer[:32] or '未填'}」，"
            "看看哪一个前提条件在第一步就被忽略了？"
        )
        question = f"在「{kp_name or '本题'}」的适用条件中，题目给出的隐含约束边界是什么？"
    elif level == 2:
        guide = (
            f"{round_ack}{thought_ack}方向找对了！接下来依据权威知识卡片的核心方法骨架：{basis}。"
            "请试着只列出第一步关键关系式或状态转移条件，暂不急于化简最终答案。"
        )
        question = "把题干条件代入上述核心关系后，决定下一步走向的关键判别式或边界值是什么？"
    else:
        guide = (
            f"{round_ack}{thought_ack}完整溯源拆解：本题围绕「{kp_name or '核心考点'}」展开，权威依据为：{basis}。"
            f"原卷在「{error_type or '关键推导环节'}」处产生偏差；规范步骤应先验证前提定义域/边界条件，再套用核心关系求解并回代复验。"
        )
        question = "合上解析后，你能用一句话复述这道题下次避坑的「第一检查项」吗？"

    return {
        "step": level,
        "stepTitle": title,
        "guide": guide,
        "question": question,
        "focusPoint": kp_name or title,
        "citations": cites,
        "spoilerFree": level < 3,
        "model": "deterministic_guard",
        "roundCount": round_count,
    }
