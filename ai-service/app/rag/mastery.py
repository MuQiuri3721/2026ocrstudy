from collections import deque

DIFFICULTY = {"easy": 0.8, "medium": 1.0, "hard": 1.2}


def exam_score(items: list[tuple[float, float]]) -> float:
    """本次得分 s_k = Σ(d_i · y_i) / Σ(d_i)。items 为 (难度权重, 得分率)。"""
    total_weight = sum(d for d, _ in items)
    if total_weight <= 0:
        return 0.0
    return sum(d * y for d, y in items) / total_weight


def update_mastery(
    previous: float | None,
    score: float,
    delta_evidence: float,
    alpha: float = 0.3,
    prior_alpha: float = 1.0,
    prior_mastery: float = 0.5,
) -> float:
    """掌握度更新：首次用贝叶斯先验平滑，之后用指数滑动融合。"""
    if previous is None:
        return (score * delta_evidence + prior_alpha * prior_mastery) / (delta_evidence + prior_alpha)
    return alpha * score + (1 - alpha) * previous


def weakness_priority(mastery: float, exam_weight: float) -> float:
    """薄弱优先级 P_k = (1 - M_k) · w_k。"""
    return (1 - mastery) * exam_weight


def bfs_root_causes(
    start: str,
    mastery: dict[str, float],
    prerequisites: dict[str, list[str]],
    threshold: float = 0.65,
    max_depth: int = 3,
) -> list[dict]:
    """沿先修有向图向上 BFS，返回最深层薄弱根因。

    prerequisites: 知识点 -> 其先修知识点列表。
    返回 [{"code": ..., "depth": ..., "mastery": ...}]，按深度降序。
    """
    visited = {start}
    queue = deque([(start, 0)])
    found: list[dict] = []

    while queue:
        current, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for pre in prerequisites.get(current, []):
            if pre in visited:
                continue
            visited.add(pre)
            value = mastery.get(pre)
            if value is not None and value < threshold:
                found.append({"code": pre, "depth": depth + 1, "mastery": value})
            queue.append((pre, depth + 1))

    found.sort(key=lambda item: (-item["depth"], item["mastery"]))
    return found
