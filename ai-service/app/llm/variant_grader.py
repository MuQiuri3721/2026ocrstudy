"""变式题真批改引擎：真实 LLM 逐行批改，离线走关键概念 + 数值重合度确定性评分。"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.llm.client import LlmClient, _parse_llm_json

logger = logging.getLogger(__name__)

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_TERM_SPLIT_RE = re.compile(r"[，,。；;、\s（）()\[\]【】]+")


def grade_variant(
    llm: LlmClient,
    *,
    stem: str,
    reference_answer: str,
    reference_explanation: str = "",
    user_answer: str,
    kp_name: str = "",
    subject: str | None = None,
) -> dict[str, Any]:
    """批改学生变式作答，返回 score 0-100 / verdict / errorStep / feedback / improvementTip。"""
    if not (user_answer or "").strip():
        return _result(0, "wrong", "未填写作答",
                       "未填写作答，无法判断解题过程。",
                       "先写出关键关系式或最终结论，再提交批改。", "deterministic_rule")

    if getattr(llm, "mock", True):
        return _deterministic_grade(stem, reference_answer, reference_explanation,
                                    user_answer, kp_name)

    prompt = _build_prompt(stem, reference_answer, reference_explanation, user_answer,
                           kp_name, subject)
    payload = {
        "model": llm.model,
        "temperature": 0.2,
        "max_tokens": 800,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {"Authorization": f"Bearer {llm.api_key}"}
    client_kwargs: dict[str, Any] = {"timeout": llm.timeout, "trust_env": False}
    if getattr(llm, "_transport", None) is not None:
        client_kwargs["transport"] = llm._transport
    try:
        with httpx.Client(**client_kwargs) as client:
            response = client.post(f"{llm.base_url}/chat/completions", json=payload, headers=headers)
            if response.status_code == 400 and "response_format" in response.text.lower():
                fallback = {k: v for k, v in payload.items() if k != "response_format"}
                response = client.post(f"{llm.base_url}/chat/completions", json=fallback, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        parsed = _parse_llm_json(content)
        import math
        raw_score = float(parsed.get("score") or 0)
        if not math.isfinite(raw_score):
            raise ValueError("non-finite variant score")
        score = int(max(0, min(100, raw_score)))
        verdict = str(parsed.get("verdict") or "").strip().lower()
        if verdict not in {"correct", "partial", "wrong"}:
            verdict = "correct" if score >= 80 else ("partial" if score >= 45 else "wrong")
        return {
            "score": score,
            "verdict": verdict,
            "isCorrect": verdict == "correct",
            "errorStep": str(parsed.get("errorStep") or "").strip(),
            "feedback": str(parsed.get("feedback") or "").strip(),
            "improvementTip": str(parsed.get("improvementTip") or "").strip(),
            "model": llm.model,
        }
    except Exception as exc:
        logger.warning("变式批改 LLM 调用降级至确定性评分: %s", exc)
        return _deterministic_grade(stem, reference_answer, reference_explanation,
                                    user_answer, kp_name)


def _deterministic_grade(stem: str, reference_answer: str, reference_explanation: str,
                         user_answer: str, kp_name: str) -> dict[str, Any]:
    reference = " ".join(item for item in (reference_answer, reference_explanation, kp_name) if item)
    terms = [
        term for term in _TERM_SPLIT_RE.split(reference)
        if len(term.strip()) >= 2 and term.strip() not in {"题目", "答案", "解析"}
    ]
    answer_text = user_answer.strip()
    if terms:
        term_scores = [_term_coverage(term.strip(), answer_text) for term in terms]
        coverage = sum(term_scores) / len(term_scores)
    else:
        term_scores = []
        norm_ref = re.sub(r"\s+", "", reference_answer or "").lower()
        norm_ans = re.sub(r"\s+", "", answer_text).lower()
        if norm_ref:
            coverage = 1.0 if norm_ans == norm_ref else 0.0
        else:
            coverage = 1.0 if norm_ans else 0.0

    ref_numbers = set(_NUMBER_RE.findall(reference_answer))
    user_numbers = set(_NUMBER_RE.findall(answer_text))
    number_ratio = (len(ref_numbers & user_numbers) / len(ref_numbers)) if ref_numbers else coverage

    score = int(round(max(0.0, min(1.0, 0.65 * coverage + 0.35 * number_ratio)) * 100))
    if score >= 80:
        verdict = "correct"
        error_step = ""
        feedback = f"关键结论与参考要素匹配度较高（{score}/100），解题方向正确。"
        tip = "保持当前步骤，并补写一步回代或边界校验。"
    elif score >= 45:
        verdict = "partial"
        missing = [terms[index] for index, value in enumerate(term_scores) if value < 0.6][:5]
        error_step = "关键步骤或结论不完整"
        feedback = f"已抓到部分关键要素（{score}/100），但仍缺少：{'、'.join(missing) or '完整推导'}。"
        tip = "对照参考解析补齐缺失的关系式或边界条件，再复述一次完整路径。"
    else:
        verdict = "wrong"
        error_step = "关键概念或数值未命中"
        feedback = f"作答与参考答案关键要素重合度低（{score}/100），暂未形成有效解题路径。"
        tip = f"先回到「{kp_name or '本考点'}」定义与核心公式，写出第一步关系式再计算。"

    result = _result(score, verdict, error_step, feedback, tip, "deterministic_rule")
    result["matchedKeywords"] = sum(1 for value in term_scores if value >= 0.6)
    result["totalKeywords"] = len(terms)
    result["numberRatio"] = round(number_ratio, 3)
    return result


def _term_coverage(term: str, user_answer: str) -> float:
    if not term:
        return 0.0
    if term in user_answer:
        return 1.0
    chars = {char for char in term if not char.isspace()}
    if not chars:
        return 0.0
    return sum(1 for char in chars if char in user_answer) / len(chars)


def _result(score: int, verdict: str, error_step: str, feedback: str,
            tip: str, model: str) -> dict[str, Any]:
    return {
        "score": score,
        "verdict": verdict,
        "isCorrect": verdict == "correct",
        "errorStep": error_step,
        "feedback": feedback,
        "improvementTip": tip,
        "model": model,
    }


def _build_prompt(stem: str, reference_answer: str, reference_explanation: str,
                  user_answer: str, kp_name: str, subject: str | None) -> str:
    return (
        "你是「知阅启思」的变式题批改导师。请逐行核对学生的解题步骤，"
        "判断关键概念、关系式、数值与最终结论是否正确。\n"
        f"学科：{subject or 'math_high'}；考点：{kp_name or '本考点'}\n"
        f"变式题干：{stem}\n"
        f"参考答案：{reference_answer}\n"
        f"参考解析：{reference_explanation or '无'}\n"
        f"学生作答：{user_answer}\n\n"
        "严格输出 JSON（不要 Markdown）：\n"
        '{"score":0-100整数,"verdict":"correct|partial|wrong","errorStep":"首个错误步骤，无则空串",'
        '"feedback":"逐行批改反馈，指出对错与证据","improvementTip":"一句可执行的改进建议"}'
    )
