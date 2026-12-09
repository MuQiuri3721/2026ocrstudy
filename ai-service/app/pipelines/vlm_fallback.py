from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable

import numpy as np

from app.pipelines.ocr_adapter import OcrBlock, select_vlm_candidates

VLM_MAX_PER_TASK = 5


@dataclass(frozen=True)
class VlmCandidate:
    block: OcrBlock
    crop: np.ndarray


@dataclass
class VlmRefinement:
    block: OcrBlock
    vlm_text: str | None
    adopted: bool
    needs_review: bool
    edit_ratio: float


def normalize_text(text: str) -> str:
    return "".join(text.split())


def edit_distance_ratio(left: str, right: str) -> float:
    """归一化编辑距离，范围 0–1。"""
    a, b = normalize_text(left), normalize_text(right)
    if not a and not b:
        return 0.0
    if not a or not b:
        return 1.0

    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            cost = 0 if char_a == char_b else 1
            current.append(min(current[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1] / max(len(a), len(b))


def build_candidates(image: np.ndarray, blocks: list[OcrBlock]) -> list[VlmCandidate]:
    """按置信度筛选并裁剪区域，硬上限 5 块。"""
    selected = select_vlm_candidates(blocks)
    height, width = image.shape[:2]
    candidates: list[VlmCandidate] = []
    for block in selected:
        x1, y1, x2, y2 = block.bbox
        left = max(0, min(int(x1), width))
        top = max(0, min(int(y1), height))
        right = max(0, min(int(x2), width))
        bottom = max(0, min(int(y2), height))
        if right <= left or bottom <= top:
            continue
        candidates.append(VlmCandidate(block=block, crop=image[top:bottom, left:right].copy()))
    return candidates[:VLM_MAX_PER_TASK]


async def refine_with_vlm(
    candidates: list[VlmCandidate],
    vlm_call: Callable[[np.ndarray], Awaitable[str | None]],
    concurrency: int = 5,
    timeout: float = 6.0,
    distance_threshold: float = 0.5,
) -> list[VlmRefinement]:
    """并发复核低置信区域。冲突时保留原 OCR 文本并标记 needs_review。"""
    if len(candidates) > VLM_MAX_PER_TASK:
        raise ValueError(f"VLM candidates exceed hard limit {VLM_MAX_PER_TASK}")

    semaphore = asyncio.Semaphore(max(1, concurrency))

    async def run(candidate: VlmCandidate) -> VlmRefinement:
        async with semaphore:
            try:
                vlm_text = await asyncio.wait_for(vlm_call(candidate.crop), timeout=timeout)
            except Exception:
                return VlmRefinement(candidate.block, None, False, True, 1.0)

        if not vlm_text:
            return VlmRefinement(candidate.block, None, False, True, 1.0)

        ratio = edit_distance_ratio(candidate.block.text, vlm_text)
        if ratio <= distance_threshold:
            return VlmRefinement(candidate.block, vlm_text, True, False, ratio)
        return VlmRefinement(candidate.block, vlm_text, False, True, ratio)

    return list(await asyncio.gather(*(run(candidate) for candidate in candidates)))
