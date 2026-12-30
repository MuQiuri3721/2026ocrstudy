"""跨卷成长归因与考前冲刺教练：真实 LLM 结构化输出，离线按真实统计确定性降级。"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.llm.client import LlmClient, _parse_llm_json

logger = logging.getLogger(__name__)


def generate_growth_report(
    llm: LlmClient,
    *,
    subject: str | None,
    exams: list[dict] | None,
    conquered_kps: list[dict] | None,
    recurring_weak_kps: list[dict] | None,
    summary: dict | None,
) -> dict[str, Any]:
    """生成考前冲刺教练报告；无 Key、mock 或调用失败时使用确定性策略。"""
    normalized_exams = [item for item in (exams or []) if isinstance(item, dict)]
    conquered = [item for item in (conquered_kps or []) if isinstance(item, dict)]
    recurring = [item for item in (recurring_weak_kps or []) if isinstance(item, dict)]
    stats = summary if isinstance(summary, dict) else {}
    fallback = _deterministic_report(normalized_exams, conquered, recurring, stats)

    if getattr(llm, "mock", True):
        return fallback

    prompt = _build_prompt(subject, normalized_exams, conquered, recurring, stats)
    payload = {
        "model": llm.model,
        "temperature": 0.35,
        "max_tokens": 900,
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
                without_format = {key: value for key, value in payload.items() if key != "response_format"}
                response = client.post(f"{llm.base_url}/chat/completions",
                                       json=without_format, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        parsed = _parse_llm_json(content)
        return _sanitize_report(parsed, fallback, llm.model, len(normalized_exams))
    except Exception as exc:
        logger.warning("跨卷冲刺教练 LLM 调用降级至确定性策略: %s", exc)
        return fallback


_INTERNAL_CODE_RE = re.compile(
    r"\s*[（(]?\s*(?:cnm_[a-zA-Z0-9_-]+|"
    r"(?:HS|MS|PS|CS|KP|PHY|CHEM|BIO|ENG|CHI|HIST|GEO|POL|MATH|COLLEGE|LINEAR|"
    r"DISCRETE|PROBABILITY|DATABASE|SOFTWARE|DIGITAL|ANALOG|PROGRAMMING)"
    r"[A-Z0-9_]*-[A-Z0-9_-]{2,})\s*[）)]?"
)


def _clean_text(text: str) -> str:
    cleaned = _INTERNAL_CODE_RE.sub("", text or "")
    cleaned = re.sub(r"[（(]\s*[,，、;；\s]*[）)]", "", cleaned)
    cleaned = re.sub(r"[,，、]{2,}", "、", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def _align_exam_count(headline: str, exam_count: int) -> str:
    if not headline or exam_count <= 0:
        return headline
    return re.sub(
        r"(?<![0-9.])\d+(?=\s*[份套张次]?(?:跨学科|归档|模拟|阶段)?(?:试卷|考卷|卷))",
        str(exam_count),
        headline,
        count=1,
    )


def _sanitize_report(
    parsed: dict,
    fallback: dict[str, Any],
    model: str,
    exam_count: int = 0,
) -> dict[str, Any]:
    if not isinstance(parsed, dict):
        return fallback
    headline = _align_exam_count(_clean_text(str(parsed.get("headline") or "").strip()), exam_count)
    highlights = [_clean_text(s) for s in _string_list(parsed.get("conqueredHighlights"))]
    highlights = [s for s in highlights if s]
    risks = [_clean_text(s) for s in _string_list(parsed.get("persistentRisks"))]
    risks = [s for s in risks if s]
    checklist = [_clean_text(s) for s in _string_list(parsed.get("examDayChecklist"))]
    checklist = [s for s in checklist if s]
    predicted = _clean_text(str(parsed.get("predictedGainRange") or "").strip())
    if not headline or not highlights or not risks or not checklist or not predicted:
        return fallback
    return {
        "headline": headline,
        "conqueredHighlights": highlights[:3],
        "persistentRisks": risks[:3],
        "examDayChecklist": checklist[:4],
        "predictedGainRange": predicted,
        "model": model,
    }


def _string_list(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    return [str(item).strip() for item in raw if str(item).strip()]


def _deterministic_report(exams: list[dict], conquered: list[dict],
                          recurring: list[dict], summary: dict) -> dict[str, Any]:
    if not exams:
        return {
            "headline": "暂无已解析试卷，先完成一份完整试卷建立成长基线。",
            "conqueredHighlights": ["完成首份试卷后，这里会展示跨卷掌握度回升的考点。"],
            "persistentRisks": ["暂未暴露顽固盲点，先建立第一份错题画像。"],
            "examDayChecklist": [
                "先完成一份完整试卷，确保题目、批改与归因全部落库。",
                "开考先写「定义域 / 适用条件 / 符号」三查清单。",
                "交卷前 5 分钟回看最不确定的两道题。",
            ],
            "predictedGainRange": "先建立基线，再按首卷错因给出提分区间。",
            "model": "deterministic_rule",
        }

    first_accuracy = _number(exams[0].get("accuracyRate"))
    last_accuracy = _number(exams[-1].get("accuracyRate"))
    accuracy_delta = _number(summary.get("accuracyDelta"), last_accuracy - first_accuracy)
    conquered_count = int(_number(summary.get("conqueredCount"), len(conquered)))
    recurring_count = int(_number(summary.get("recurringWeakCount"), len(recurring)))

    headline = (
        f"{len(exams)} 份试卷横向对比：正确率 {first_accuracy:.1f}% → {last_accuracy:.1f}%，"
        f"已攻克 {conquered_count} 个考点，仍有 {recurring_count} 个顽固盲点需要考前守住。"
    )

    highlights: list[str] = []
    for item in conquered[:3]:
        name = _name(item)
        first = _number(item.get("firstMastery"))
        latest = _number(item.get("latestMastery"))
        gain = _number(item.get("gain"), latest - first)
        highlights.append(f"{name}：掌握度 {first * 100:.0f}% → {latest * 100:.0f}%（{gain * 100:+.0f}%）")
    if not highlights:
        highlights.append(f"跨卷正确率变化 {accuracy_delta:+.1f} 个百分点，继续保持每日复盘。")

    risks: list[str] = []
    for item in recurring[:3]:
        name = _name(item)
        appearances = int(_number(item.get("appearances")))
        latest = _number(item.get("latestMastery"))
        risks.append(
            f"{name}：累计错 {appearances} 次，最新掌握度 {latest * 100:.0f}%，"
            "考前优先做 3 道变式并复述解题第一步。"
        )
    if not risks:
        risks.append("暂未发现跨卷反复暴露的盲点，保持每日 FSRS 复习与错题回看节奏。")

    focus_name = _name(recurring[0]) if recurring else (
        _name(conquered[0]) if conquered else "最薄弱考点")
    checklist = [
        f"考前 10 分钟：完成「{focus_name}」3 道变式热身，重点复述第一步。",
        "开考先写「定义域 / 适用条件 / 符号」三查清单，避免重复错因。",
        f"遇到「{focus_name}」先停 10 秒，口述解题路径再动笔。",
        "交卷前 5 分钟回看已攻克考点的边界与符号。",
    ]

    avg_delta = _number(summary.get("avgMasteryDelta"))
    if avg_delta > 0:
        low = max(2, min(15, int(round(abs(avg_delta) * 100 * 0.5))))
        predicted = f"按当前成长斜率，考前可再提 {low}–{low + 3} 分。"
    else:
        predicted = "先稳住当前水平，考前目标再提 2–5 分。"

    return {
        "headline": headline,
        "conqueredHighlights": highlights,
        "persistentRisks": risks,
        "examDayChecklist": checklist,
        "predictedGainRange": predicted,
        "model": "deterministic_rule",
    }


def _build_prompt(subject: str | None, exams: list[dict], conquered: list[dict],
                  recurring: list[dict], summary: dict) -> str:
    clean_exams = [
        {
            "title": e.get("title"),
            "subjectName": e.get("subjectName"),
            "questionCount": e.get("questionCount"),
            "wrongCount": e.get("wrongCount"),
            "accuracyRate": e.get("accuracyRate"),
            "avgMastery": e.get("avgMastery"),
        }
        for e in exams
    ]
    clean_conquered = [
        {
            "kpName": _name(c),
            "firstMastery": c.get("firstMastery"),
            "latestMastery": c.get("latestMastery"),
            "gain": c.get("gain"),
        }
        for c in conquered
    ]
    clean_recurring = [
        {
            "kpName": _name(r),
            "appearances": r.get("appearances"),
            "latestMastery": r.get("latestMastery"),
        }
        for r in recurring
    ]
    evidence = {
        "subject": subject or "all",
        "examCount": len(exams),
        "exams": clean_exams,
        "conqueredKps": clean_conquered,
        "recurringWeakKps": clean_recurring,
        "summary": summary,
    }
    return (
        "你是「知阅启思」的考前冲刺教练。请基于以下真实跨卷学习数据，输出严格 JSON（不要 Markdown）：\n"
        f"{json.dumps(evidence, ensure_ascii=False)}\n\n"
        "要求：\n"
        f"1. headline 一句话总结跨卷成长，试卷份数必须严格写成 {len(exams)} 份（与 examCount 完全一致），并引用正确率变化或已攻克数量；\n"
        "2. conqueredHighlights 2-3 条，必须引用 conqueredKps 中的中文考点名与掌握度变化；\n"
        "3. persistentRisks 2-3 条，必须引用 recurringWeakKps 中的中文考点名、错误次数或最新掌握度；\n"
        "4. examDayChecklist 3-4 条可执行的考前动作；\n"
        "5. predictedGainRange 给出考前可提分区间；\n"
        "6. 严禁在任何字段中输出内部编码或卡片 ID（如 HS-M-DER-003、cnm_h198、KP-xxx 等），一律使用中文知识点名称；\n"
        '输出格式：{"headline":"","conqueredHighlights":[""],"persistentRisks":[""],'
        '"examDayChecklist":[""],"predictedGainRange":""}'
    )


def _name(item: dict) -> str:
    return str(item.get("kpName") or item.get("kpCode") or "未命名考点").strip()


def _number(value: Any, fallback: float = 0.0) -> float:
    import math
    try:
        num = float(value)
        return num if math.isfinite(num) else fallback
    except (TypeError, ValueError):
        return fallback
