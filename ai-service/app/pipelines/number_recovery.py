"""小字号题号找回。

真卷里题号常常只有 12–16px，整页 OCR 时会被丢掉（`real_0` 的 Q5/Q7、`R03` 的 Q6）。
这里只对左侧窄条放大 2 倍再跑一次同一套 OCR，把"以数字开头的行"当锚点补回去。
"""
from __future__ import annotations

import re
from dataclasses import replace

import cv2
import numpy as np

from app.pipelines.structure import TextLine, question_number

_LEADING_NUMBER = re.compile(r"^\s*(\d{1,2})\s*[.、．)）]")
_DECIMAL_GUARD = re.compile(r"^\s*\d{1,2}[.．]\d")

LEFT_RATIO = 0.16
SCALE = 2.0
MAX_QUESTION_NUMBER = 40


def recover_anchors(image: np.ndarray, adapter, page_width: int) -> list[tuple[float, int]]:
    """返回 [(y, 题号)]，y 已换算回原图坐标。"""
    height, width = image.shape[:2]
    strip_width = int(width * LEFT_RATIO)
    if strip_width < 40 or height < 200:
        return []

    strip = image[:, :strip_width]
    enlarged = cv2.resize(strip, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_CUBIC)
    try:
        result = adapter.parse_image(enlarged, page_no=1)
    except Exception:  # 识别失败不该影响主流程
        return []

    anchors: list[tuple[float, int]] = []
    for block in result.blocks:
        text = block.text.strip()
        if _DECIMAL_GUARD.match(text):  # 3.2 由题意可知：小数不是题号
            continue
        match = _LEADING_NUMBER.match(text)
        if not match:
            continue
        number = int(match.group(1))
        if number <= 0 or number > MAX_QUESTION_NUMBER:
            continue
        y = block.bbox[1] / SCALE
        if anchors and abs(anchors[-1][0] - y) < 8 and anchors[-1][1] == number:
            continue
        anchors.append((y, number))
    return anchors


def attach_numbers(lines: list[TextLine], anchors: list[tuple[float, int]],
                   page_width: int) -> tuple[list[TextLine], int]:
    """把找回的题号挂到对应文本行上，返回 (新行列表, 补上的数量)。"""
    if not anchors or not lines:
        return lines, 0

    left_limit = page_width * 0.20
    ordered = sorted(range(len(lines)), key=lambda index: lines[index].y1)
    taken: set[int] = set()
    patched = list(lines)
    applied = 0

    for y, number in anchors:
        target = None
        for index in ordered:
            if index in taken:
                continue
            line = lines[index]
            if line.x1 > left_limit:
                continue
            if question_number(line.text) is not None:
                continue
            if line.y1 + line.height < y - 4:
                continue
            if line.y1 > y + 1.6 * line.height:
                break
            target = index
            break
        if target is None:
            continue
        line = lines[target]
        patched[target] = replace(line, text=f"{number}.{line.text.lstrip()}")
        taken.add(target)
        applied += 1
    return patched, applied
