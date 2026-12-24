from dataclasses import dataclass

import numpy as np

from app.llm.citation_guard import Claim, validate_citations
from app.rag.embedder import Embedder
from app.rag.index_reader import RetrievedChunk

DEFAULT_SUPPORT_THRESHOLD = 0.45
DEFAULT_RETRIEVE_THRESHOLD = 0.20


@dataclass
class GuardOutcome:
    passed: bool
    is_refused: bool
    attempts: int
    errors: list[str]
    min_support_sim: float
    payload: dict | None
    reason: str | None = None


def cosine_similarity(left: str, right: str, embedder: Embedder) -> float:
    vectors = embedder.encode([left, right])
    if vectors.shape[0] < 2:
        return 0.0
    a, b = vectors[0], vectors[1]
    denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.dot(a, b) / denominator) if denominator > 0 else 0.0


def semantic_support(
    claims: list[Claim],
    citations: list[dict],
    chunk_texts: dict[str, str],
    embedder: Embedder,
    threshold: float = DEFAULT_SUPPORT_THRESHOLD,
) -> tuple[float, list[str]]:
    """防线 B：校验每条结论与所引原文的语义支撑度。"""
    mapping: dict[str, list[str]] = {}
    for item in citations:
        if not isinstance(item, dict):
            continue
        claim_id = str(item.get("claim_id", ""))
        raw_codes = item.get("chunk_codes", [])
        if isinstance(raw_codes, str):
            raw_codes = [raw_codes]
        elif not isinstance(raw_codes, list):
            raw_codes = []
        mapping.setdefault(claim_id, []).extend(str(code) for code in raw_codes)

    minimum = 1.0
    weak: list[str] = []
    for claim in claims:
        codes = mapping.get(claim.claim_id, [])
        texts = [chunk_texts[code] for code in codes if code in chunk_texts]
        if not texts:
            weak.append(claim.claim_id)
            minimum = 0.0
            continue
        vectors = embedder.encode([claim.text, *texts])
        claim_vector = vectors[0]
        claim_norm = float(np.linalg.norm(claim_vector))
        best = 0.0
        for index in range(1, vectors.shape[0]):
            other = vectors[index]
            denominator = claim_norm * float(np.linalg.norm(other))
            if denominator > 0:
                best = max(best, float(np.dot(claim_vector, other) / denominator))
        minimum = min(minimum, best)
        if best < threshold:
            weak.append(claim.claim_id)
    return minimum, weak


def run_guard(
    payload: dict,
    retrievals: list[RetrievedChunk],
    embedder: Embedder,
    support_threshold: float = DEFAULT_SUPPORT_THRESHOLD,
) -> GuardOutcome:
    if not isinstance(payload, dict):
        return GuardOutcome(False, False, 0, ["模型返回非对象 JSON"], 0.0, None, "invalid_payload")
    allowed = {item.chunk_code for item in retrievals}
    raw_claims = payload.get("analysis") or []
    if not isinstance(raw_claims, list):
        raw_claims = []
    cleaned_claims: list[dict] = []
    claims: list[Claim] = []
    for index, item in enumerate(raw_claims):
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        raw_cid = item.get("claim_id")
        cid = str(raw_cid).strip() if raw_cid is not None and str(raw_cid).strip() else f"c{index}"
        cleaned_claims.append({**item, "claim_id": cid, "text": text})
        claims.append(Claim(cid, text))
    if not claims:
        return GuardOutcome(False, False, 0, ["模型未输出有效归因结论"], 0.0, None, "empty_analysis")

    raw_citations = payload.get("citations") or []
    cleaned_citations: list[dict] = []
    if isinstance(raw_citations, list):
        for item in raw_citations:
            if not isinstance(item, dict):
                continue
            raw_cid = item.get("claim_id")
            cid = str(raw_cid).strip() if raw_cid is not None and str(raw_cid).strip() else ""
            raw_codes = item.get("chunk_codes")
            if isinstance(raw_codes, str):
                codes = [raw_codes.strip()] if raw_codes.strip() else []
            elif isinstance(raw_codes, list):
                codes = [str(c).strip() for c in raw_codes if c is not None and str(c).strip()]
            else:
                codes = []
            cleaned_citations.append({**item, "claim_id": cid, "chunk_codes": codes})

    sanitized_payload = {**payload, "analysis": cleaned_claims, "citations": cleaned_citations}

    errors = validate_citations(claims, cleaned_citations, allowed)
    if errors:
        return GuardOutcome(False, False, 0, errors, 0.0, sanitized_payload, "citation")

    chunk_texts = {item.chunk_code: item.content for item in retrievals}
    minimum, weak = semantic_support(claims, cleaned_citations, chunk_texts, embedder, support_threshold)
    if weak:
        return GuardOutcome(False, False, 0, [f"弱支撑 claim: {', '.join(weak)}"], minimum, sanitized_payload, "support")

    return GuardOutcome(True, False, 0, [], minimum, sanitized_payload, None)


def analyze_with_guard(
    llm,
    embedder: Embedder,
    stem: str,
    retrievals: list[RetrievedChunk],
    retrieve_threshold: float = DEFAULT_RETRIEVE_THRESHOLD,
    support_threshold: float = DEFAULT_SUPPORT_THRESHOLD,
    max_attempts: int = 2,
    subject: str | None = None,
) -> GuardOutcome:
    """检索 → 生成 → 双校验 → 重试 1 次 → 仍失败则拒答。"""
    if not retrievals:
        return GuardOutcome(False, True, 0, ["无召回结果"], 0.0, None, "no_retrieval")
    if max(item.score for item in retrievals) < retrieve_threshold:
        return GuardOutcome(False, True, 0, ["召回最高分低于阈值"], 0.0, None, "low_retrieval")

    errors: list[str] = []
    last: GuardOutcome | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            if subject:
                payload = llm.analyze(stem, retrievals, errors if errors else None, subject=subject)
            else:
                payload = llm.analyze(stem, retrievals, errors if errors else None)
        except Exception as exc:
            last = GuardOutcome(False, False, attempt, [f"模型输出解析或调用失败: {exc}"], 0.0, None, "llm_error")
            errors = ["请严格输出完整合法的精简 JSON（禁止截断，反斜杠须双写）"]
            continue
        try:
            outcome = run_guard(payload, retrievals, embedder, support_threshold)
        except Exception as exc:
            last = GuardOutcome(False, False, attempt, [f"双防线校验异常: {exc}"], 0.0, None, "guard_error")
            errors = ["请严格按指定 JSON 结构输出 analysis 与 citations 数组"]
            continue
        outcome.attempts = attempt
        if outcome.passed:
            return outcome
        last = outcome
        errors = outcome.errors or ["引用或语义支撑不通过"]

    assert last is not None
    last.is_refused = True
    # 拒答时清空未通过校验的论断/假引用/变式，防止泄露到下游档案
    last.payload = None
    return last
