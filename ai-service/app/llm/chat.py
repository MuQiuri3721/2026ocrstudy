"""通用学科对话：支持「苏格拉底引导」与「直接讲解」两种模式。

两种模式的差别只在系统提示与是否允许剧透答案；
检索、引用编号校验与离线降级逻辑共用，保证没有 API Key 时也能给出可用回复。
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.llm.client import LlmClient
from app.llm.triage import TierSpec, classify, tier_payload
from app.pipelines.subject_templates import subject_label
from app.rag.index_reader import RetrievedChunk

logger = logging.getLogger(__name__)

MAX_HISTORY = 8
MAX_REPLY_CHARS = 600
SOCRATIC_LIMIT = 180

SOCRATIC_SYSTEM = (
    "你是「知阅启思」{subject}学科的苏格拉底式导师。\n"
    "规则：\n"
    "1) 不直接给出最终答案或完整解题步骤；\n"
    "2) 每轮只推进一小步：先用一句话复述学生的卡点，再给 1 个聚焦追问或极小的提示；\n"
    "3) 需要给公式骨架时，最多留一个空位让学生自己补全；\n"
    "4) 用下方知识卡片的编号标注依据，格式如 [PHY-MAG-04-0003]，每轮至少引用一个编号；确实没有可用卡片时才不引用；\n"
    "5) 中文，{limit} 字以内，公式用 $...$ 包裹；\n"
    "6) 学生明确说“直接告诉我”时，也只给方法方向，仍留一步让他自己算；\n"
    "7) 本题层级 {tier_label}：最多推进 {steps} 个小步，不要一次给完整解答。\n"
    "可用知识卡片：\n{cards}\n"
    "本轮可引用的编号（必须从中选择）：{codes}"
)

DIRECT_SYSTEM = (
    "你是「知阅启思」{subject}学科的讲解答疑助手。\n"
    "要求：\n"
    "1) 先给结论或核心公式，再给 2–4 步推导/要点，避免空话；\n"
    "2) 用下方知识卡片编号标注依据（如 [PHY-MAG-04-0003]），每条结论后至少引用一个编号；确实没有任何可用卡片时才说明“以下为通用讲解”；\n"
    "3) 中文，{limit} 字以内，公式用 $...$ 包裹；\n"
    "4) 结尾给 1 条自查建议（学生可以立刻做的一步）；\n"
    "5) 本题层级 {tier_label}：{tier_rule}\n"
    "可用知识卡片：\n{cards}\n"
    "本轮可引用的编号（必须从中选择）：{codes}"
)


def _card_lines(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "（暂无知识卡片，请基于学科常识作答并说明没有引用依据）"
    return "\n".join(f"[{c.chunk_code}] {c.content[:200]}" for c in chunks[:5])


def _card_code_list(chunks: list[RetrievedChunk]) -> str:
    """把候选编号单独列出，降低模型漏写引用编号的概率。"""
    if not chunks:
        return "（无）"
    return "、".join(f"[{c.chunk_code}]" for c in chunks[:5])


def _normalize_messages(messages: list[dict] | None) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    for item in messages or []:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user")
        content = str(item.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            continue
        cleaned.append({"role": role, "content": content[:2000]})
    return cleaned[-MAX_HISTORY:]


def _extract_citations(text: str, allowed: list[str]) -> list[str]:
    hits: list[str] = []
    for code in allowed:
        if f"[{code}]" in text or code in text:
            hits.append(code)
    return hits


def _mock_reply(mode: str, question: str, chunks: list[RetrievedChunk],
                spec: TierSpec | None = None) -> dict[str, Any]:
    """离线降级：用检索到的知识卡片拼一条结构化的确定性回复。

    分层体现在长度与结构上：T0 一句话、T1 定义+作用、T2 起才展开步骤。
    """
    first = chunks[0] if chunks else None
    code = first.chunk_code if first else ""
    basis = (first.content if first else "").strip()
    cite = f"[{code}]" if code else ""
    tier = tier_payload(spec) if spec else None
    limit = spec.reply_limit if spec else MAX_REPLY_CHARS

    if mode == "socratic":
        steps = spec.steps if spec else 1
        if basis:
            reply = (
                f"先不急着套公式。你问的是「{question[:24]}」，可以先回到卡片里的这句话："
                f"{basis[:80]}{'…' if len(basis) > 80 else ''}{cite}\n\n"
                f"那你能先说出题目里哪个量是保持不变的？（本题拆成 {max(steps, 1)} 小步推进）"
            )
        else:
            reply = (
                f"先不急着套公式。针对「{question[:24]}」，你能先用一句话说清题目要你求什么、"
                "已知条件里哪个是干扰项吗？"
            )
        return {
            "reply": reply[:limit],
            "mode": mode,
            "citations": [code] if code else [],
            "model": "offline-socratic",
            "grounded": bool(chunks),
            "retrieved": bool(chunks),
            "tier": tier,
        }

    if spec and spec.code == "T0":
        reply = f"{basis[:80]}{'…' if len(basis) > 80 else ''}{cite}" if basis else \
            f"「{question[:24]}」属于概念性问法，建议回到教材对应定义确认。"
    elif spec and spec.code == "T1":
        reply = (
            f"结论：{basis[:100]}{'…' if len(basis) > 100 else ''}{cite}\n\n"
            "它解决的问题：先用一句话说明这个结论在什么条件下成立，再举一个最小例子。\n\n"
            "自查：你能举出一个它不成立的例子吗？"
        )
    elif basis:
        reply = (
            f"结论要点：{basis[:120]}{'…' if len(basis) > 120 else ''}{cite}\n\n"
            "怎么用：\n"
            "1) 先判断题目是否满足该结论的适用条件；\n"
            "2) 代入已知量前先统一单位、规定正方向；\n"
            "3) 算完回代检验数量级与符号。\n\n"
            "自查：把这道题的条件逐条对照上面的适用条件，有哪一条不满足？"
        )
    else:
        reply = (
            f"关于「{question[:24]}」：以下是通用讲解，未检索到可引用的课标卡片。\n"
            "1) 先写清已知量与目标量；\n"
            "2) 选择与该目标量直接相关的定义式或定理；\n"
            "3) 代入并检验单位与符号。\n\n"
            "自查：你能用一句话说出为什么选这个公式吗？"
        )
    return {
        "reply": reply[:limit],
        "mode": mode,
        "citations": [code] if code else [],
        "model": "offline-direct",
        "grounded": bool(chunks),
        "retrieved": bool(chunks),
        "tier": tier,
    }


def generate_chat_reply(
    llm: LlmClient,
    *,
    mode: str,
    effort: str | None = None,
    messages: list[dict] | None,
    subject: str = "math_high",
    retrievals: list[RetrievedChunk] | None = None,
    retrieval_error: str | None = None,
) -> dict[str, Any]:
    """生成一轮对话回复，返回统一结构给 Java 侧。

    retrieval_error 非空表示分片检索环节发生工程故障（而非语义未命中）。
    故障时回复拿不到任何知识卡片约束，调用方必须能感知这一降级，
    不能把它与「正常检索到 0 条、模型声明无引用依据」混为一谈。
    """
    normalized_mode = "socratic" if str(mode).lower() == "socratic" else "direct"
    normalized_effort = effort if effort in {"light", "socratic", "deep"} else (
        "socratic" if normalized_mode == "socratic" else "deep"
    )
    history = _normalize_messages(messages)
    question = next((m["content"] for m in reversed(history) if m["role"] == "user"), "").strip()
    if not question:
        question = "请帮我梳理当前学科的薄弱点。"
    chunks = list(retrievals or [])
    allowed = [c.chunk_code for c in chunks]
    spec = classify(question)
    tier = tier_payload(spec)
    default_limit = SOCRATIC_LIMIT if normalized_mode == "socratic" else spec.reply_limit
    limit = min(default_limit, spec.reply_limit)
    if normalized_effort == "light":
        limit = min(limit, 260)

    if retrieval_error:
        # 检索环节发生工程故障（分片缺失 / 索引未构建 / 向量维度不匹配 / 嵌入模型损坏）：
        # 此时既拿不到知识卡片，也没有引用闭合校验约束模型输出，让模型继续作答等于
        # 绕过整套防幻觉机制——实测会凭空编造题目与解法，且用户无从分辨。
        # 与单题归因 analyze_with_guard「无召回即拒答」的处理取向保持一致。
        return {
            "reply": (
                f"「{subject_label(subject)}」的知识库检索暂时不可用，"
                "本次不给出讲解，以免提供没有知识卡片依据的内容。"
                "请稍后重试，或切换到具体学科后再试。"
            ),
            "mode": normalized_mode,
            "citations": [],
            "model": "degraded-no-retrieval",
            "grounded": False,
            "retrieved": False,
            "tier": tier,
            "retrievalError": retrieval_error,
        }

    if getattr(llm, "mock", True):
        result = _mock_reply(normalized_mode, question, chunks, spec)
        if retrieval_error:
            result["retrievalError"] = retrieval_error
        return result

    template = SOCRATIC_SYSTEM if normalized_mode == "socratic" else DIRECT_SYSTEM
    effort_hint = (
        "\n【回复深度：快速点拨】仅用 2-3 句点明核心关系与避坑点，最后附 1 个关键自检问题，不展开冗长推导。"
        if normalized_effort == "light"
        else (
            "\n【回复深度：深度拆解】给出系统化公式推导、适用边界与知识卡编号溯源。"
            if normalized_effort == "deep"
            else ""
        )
    )
    system = template.format(subject=subject_label(subject), limit=limit, cards=_card_lines(chunks),
                             codes=_card_code_list(chunks),
                             tier_label=spec.label, tier_rule=spec.rule, steps=max(spec.steps, 1)) + effort_hint
    payload_messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    payload_messages += history[-MAX_HISTORY:]
    payload = {
        "model": llm.model,
        "temperature": 0.35 if normalized_mode == "socratic" else 0.2,
        "max_tokens": spec.max_tokens,
        "messages": payload_messages,
    }
    headers = {"Authorization": f"Bearer {llm.api_key}"}
    client_kwargs: dict[str, Any] = {"timeout": llm.timeout, "trust_env": False}
    if getattr(llm, "_transport", None) is not None:
        client_kwargs["transport"] = llm._transport
    try:
        with httpx.Client(**client_kwargs) as client:
            resp = client.post(f"{llm.base_url}/chat/completions", json=payload, headers=headers)
            resp.raise_for_status()
            raw = resp.json()["choices"][0]["message"]["content"]
        raw_reply = str(raw or "").strip()
        if not raw_reply:
            raise ValueError("empty reply")
        citations = _extract_citations(raw_reply, allowed)
        reply = raw_reply[: max(MAX_REPLY_CHARS, 1800)]
        result = {
            "reply": reply,
            "mode": normalized_mode,
            "citations": citations,
            "model": llm.model,
            "grounded": bool(citations),
            # retrieved 区分「检索到候选卡片但模型没写编号」与「确实没有召回卡片」：
            # 前者答案本身有依据，只是没标注引用编号，不能与未命中知识卡混为一谈。
            "retrieved": bool(chunks),
            "tier": tier,
        }
        if retrieval_error:
            result["retrievalError"] = retrieval_error
        return result
    except Exception as exc:  # noqa: BLE001 - 任何异常都降级到确定性回复
        logger.warning("对话 LLM 调用降级: %s", exc)
        result = _mock_reply(normalized_mode, question, chunks, spec)
        if retrieval_error:
            result["retrievalError"] = retrieval_error
        return result
