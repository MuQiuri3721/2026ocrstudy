"""个性化画像导师评语引擎：真实 LLM 生成 3 条数据证据评语，离线走确定性高质量降级。"""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.llm.client import LlmClient, _parse_llm_json

logger = logging.getLogger(__name__)

DEFAULT_REVIEW_RHYTHM = "每日 20 分钟：10 分钟 FSRS 到期复习 + 10 分钟同考点变式微测；第 3 天与第 7 天各复盘一次画像。"


def generate_profile_insight(
    llm: LlmClient,
    *,
    dimensions: list[dict],
    archetype: dict | None = None,
    error_dna: list[dict] | None = None,
    leverage_targets: list[dict] | None = None,
    subject: str | None = None,
) -> dict[str, Any]:
    """生成画像评语；llm.mock 或无 Key 时返回确定性评语。"""
    dims = _normalize_dimensions(dimensions)
    errors = [item for item in (error_dna or []) if isinstance(item, dict)]
    targets = [item for item in (leverage_targets or []) if isinstance(item, dict)]
    arch = archetype if isinstance(archetype, dict) else {}
    fallback = _deterministic_insight(dims, arch, errors, targets, subject)

    if getattr(llm, "mock", True):
        return fallback

    prompt = _build_prompt(dims, arch, errors[:3], targets[:3], subject)
    payload = {
        "model": llm.model,
        "temperature": 0.4,
        "max_tokens": 700,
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
                without_format = {k: v for k, v in payload.items() if k != "response_format"}
                response = client.post(f"{llm.base_url}/chat/completions",
                                       json=without_format, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        parsed = _parse_llm_json(content)
        insights = _sanitize_insights(parsed.get("insights"), fallback["insights"])
        motto = str(parsed.get("motto") or "").strip()
        rhythm = str(parsed.get("reviewRhythm") or "").strip()
        if len(insights) != 3 or not motto or not rhythm:
            return fallback
        return {
            "insights": insights,
            "motto": motto,
            "reviewRhythm": rhythm,
            "model": llm.model,
            "subject": subject or "all",
        }
    except Exception as exc:
        logger.warning("画像评语 LLM 调用降级至确定性规则: %s", exc)
        return fallback


def _normalize_dimensions(dimensions: list[dict]) -> list[dict]:
    normalized: list[dict] = []
    for item in dimensions or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        try:
            score = float(item.get("score") or 0)
        except (TypeError, ValueError):
            score = 0.0
        normalized.append({
            "name": name,
            "score": int(max(0, min(100, round(score)))),
            "basis": str(item.get("basis") or "").strip(),
        })
    return normalized or [{"name": "综合能力", "score": 60, "basis": "暂无画像数据"}]


def _sanitize_insights(raw: Any, fallback: list[dict]) -> list[dict]:
    insights: list[dict] = []
    for index, item in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        detail = str(item.get("detail") or "").strip()
        if not title or not detail:
            continue
        evidence = str(item.get("evidence") or "").strip()
        if not evidence and index < len(fallback):
            evidence = str(fallback[index].get("evidence") or "")
        insights.append({"title": title, "detail": detail, "evidence": evidence})
        if len(insights) == 3:
            break
    return insights


def _safe_num(value: object, default: float = 0.0) -> float:
    import math
    if value is None:
        return default
    try:
        num = float(value)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError):
        return default


def _deterministic_insight(dims: list[dict], arch: dict, errors: list[dict],
                           targets: list[dict], subject: str | None) -> dict[str, Any]:
    weakest = min(dims, key=lambda item: item["score"])
    strongest = max(dims, key=lambda item: item["score"])
    top_error = errors[0] if errors else {}
    top_target = targets[0] if targets else {}
    top_kp = str(top_target.get("kpName") or top_target.get("kpCode") or weakest["name"])
    err_type = str(top_error.get("type") or "概念混淆")
    err_count = int(_safe_num(top_error.get("count"), 0.0))
    err_ratio = _safe_num(top_error.get("ratio"), 0.0)
    target_mastery = _safe_num(top_target.get("mastery"), 0.0)
    downstream = int(_safe_num(top_target.get("downstreamCount"), 0.0))

    insights = [
        {
            "title": f"先补最短板：{weakest['name']}",
            "detail": (
                f"五维雷达中「{weakest['name']}」当前 {weakest['score']}/100，是拉低总分的主要短板；"
                f"相对优势在「{strongest['name']}」（{strongest['score']}/100），可先用优势题型建立信心。"
            ),
            "evidence": f"五维雷达：{weakest['name']} {weakest['score']}/100，{strongest['name']} {strongest['score']}/100",
        },
        {
            "title": f"错因画像：{err_type}是当前最大漏点",
            "detail": (
                f"错因 DNA 显示「{err_type}」出现 {err_count} 次、占比 {err_ratio:.1f}%；"
                "建议把同类题的「第一步检查项」写成固定清单，做完先自检再动笔计算。"
            ),
            "evidence": f"错因 DNA：{err_type} {err_count} 次 / {err_ratio:.1f}%",
        },
        {
            "title": f"高杠杆突破：先拿回「{top_kp}」",
            "detail": (
                f"「{top_kp}」当前掌握度 {target_mastery * 100:.0f}%，补通后可解锁 {downstream} 个下游考点；"
                "优先做 3 道同考点变式微测，再用苏格拉底 1→2 阶复盘前提边界。"
            ),
            "evidence": f"杠杆靶点：{top_kp} 掌握度 {target_mastery * 100:.0f}%，解锁下游 {downstream} 个",
        },
    ]
    arch_title = str(arch.get("title") or "稳健进阶型")
    motto = f"本周先补「{top_kp}」，再用变式微测把「{weakest['name']}」练成稳定得分点。"
    return {
        "insights": insights,
        "motto": motto,
        "reviewRhythm": DEFAULT_REVIEW_RHYTHM,
        "model": "deterministic_rule",
        "subject": subject or "all",
        "archetypeTitle": arch_title,
    }


def _build_prompt(dims: list[dict], arch: dict, errors: list[dict],
                  targets: list[dict], subject: str | None) -> str:
    evidence = {
        "subject": subject or "all",
        "dimensions": dims,
        "archetype": {
            "title": arch.get("title"),
            "tagline": arch.get("tagline"),
            "advice": arch.get("advice"),
        },
        "errorDna": errors,
        "leverageTargets": targets,
    }
    return (
        "你是「知阅启思」的个性化学习导师。请基于以下真实学习数据，输出严格 JSON（不要 Markdown）：\n"
        f"{json.dumps(evidence, ensure_ascii=False)}\n\n"
        "要求：\n"
        "1. insights 恰好 3 条，每条包含 title（12 字内）、detail（60-100 字，必须引用上面的分数/次数/占比等数据证据）、"
        "evidence（一句话数据证据）；\n"
        "2. motto 为 1 句下周攻坚口号，短促有力；\n"
        "3. reviewRhythm 为推荐复习节奏，说明每日时长与复盘节点；\n"
        '输出格式：{"insights":[{"title":"","detail":"","evidence":""}],"motto":"","reviewRhythm":""}'
    )
