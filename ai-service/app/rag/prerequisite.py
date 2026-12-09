from __future__ import annotations

from dataclasses import dataclass

from app.rag.mastery import DIFFICULTY, bfs_root_causes, exam_score, update_mastery, weakness_priority


@dataclass(frozen=True)
class MasteryUpdate:
    kp_code: str
    score: float
    mastery_before: float | None
    mastery_after: float
    delta_evidence: float
    evidence_total: float
    evidence_status: str


def apply_observation(
    kp_code: str,
    items: list[tuple[float, float]],
    previous_mastery: float | None,
    previous_evidence: float,
    exam_weight: float = 1.0,
) -> MasteryUpdate:
    """确定性掌握度更新：同输入必然得到同一输出。"""
    delta = sum(weight for weight, _ in items)
    score = exam_score(items)
    after = update_mastery(previous_mastery, score, delta)
    evidence_total = previous_evidence + delta
    status = "sufficient" if evidence_total >= 2.0 else "insufficient"
    return MasteryUpdate(
        kp_code=kp_code,
        score=round(score, 4),
        mastery_before=previous_mastery,
        mastery_after=round(after, 4),
        delta_evidence=round(delta, 2),
        evidence_total=round(evidence_total, 2),
        evidence_status=status,
    )


def trace_root_causes(
    kp_code: str,
    mastery: dict[str, float],
    prerequisites: dict[str, list[str]],
    threshold: float = 0.65,
    max_depth: int = 3,
) -> list[dict]:
    return bfs_root_causes(kp_code, mastery, prerequisites, threshold=threshold, max_depth=max_depth)


def priority(mastery: float, exam_weight: float) -> float:
    return weakness_priority(mastery, exam_weight)


__all__ = [
    "DIFFICULTY",
    "MasteryUpdate",
    "apply_observation",
    "trace_root_causes",
    "priority",
]
