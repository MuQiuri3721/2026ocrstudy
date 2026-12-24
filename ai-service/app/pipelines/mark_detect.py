from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

RED_LOWER_1 = (0, 70, 50)
RED_UPPER_1 = (10, 255, 255)
RED_LOWER_2 = (170, 70, 50)
RED_UPPER_2 = (180, 255, 255)

MARK_CORRECT = "correct"
MARK_WRONG = "wrong"
MARK_HALF = "half"
MARK_NONE = "none"

MIN_MARK_AREA = 30
MAX_MARK_AREA_RATIO = 0.02
MAX_PAGE_MARK_RATIO = 0.02
HEADER_RATIO = 0.08
MAX_MARK_FILL_RATIO = 0.72
MAX_MARK_WIDTH_RATIO = 0.16
MIN_STAMP_AREA_RATIO = 0.015
# 实拍照片里手指(肤色)、红色印章、暗色桌面的色相也在红色区间，只能靠饱和度/亮度区分：
# 实测红笔 S≈220+，红章 S≈110–120，肤色 S≈70–100；桌面亮度 V<110。
MIN_MARK_SATURATION = 150
MIN_MARK_VALUE = 110


@dataclass(frozen=True)
class QuestionBox:
    qid: str
    x1: int
    y1: int
    x2: int
    y2: int


@dataclass(frozen=True)
class MarkResult:
    qid: str
    mark: str
    red_area: int


def is_color_image(image: np.ndarray, saturation_threshold: int = 25, ratio_threshold: float = 0.001) -> bool:
    """判断是否为彩色卷；黑白扫描件直接跳过红笔检测。"""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1]
    colorful_ratio = float(np.count_nonzero(saturation > saturation_threshold)) / saturation.size
    return colorful_ratio >= ratio_threshold


def _red_mask(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    mask1 = cv2.inRange(hsv, np.array(RED_LOWER_1, np.uint8), np.array(RED_UPPER_1, np.uint8))
    mask2 = cv2.inRange(hsv, np.array(RED_LOWER_2, np.uint8), np.array(RED_UPPER_2, np.uint8))
    return cv2.bitwise_or(mask1, mask2)


def _classify(component_pixels: np.ndarray, contour: np.ndarray) -> str:
    pixel_count = int(np.count_nonzero(component_pixels))
    if pixel_count <= 0:
        return MARK_NONE
    perimeter = cv2.arcLength(contour, True)
    if perimeter <= 0:
        return MARK_NONE
    contour_area = float(cv2.contourArea(contour))
    circularity = 4 * np.pi * contour_area / (perimeter * perimeter)

    x, y, w, h = cv2.boundingRect(contour)
    if w == 0 or h == 0:
        return MARK_NONE
    fill_ratio = pixel_count / float(w * h)

    # 按 2x2 象限统计红色像素分布：红叉四象限均衡，红勾偏向左下与右上
    half_h, half_w = component_pixels.shape[0] // 2, component_pixels.shape[1] // 2
    quadrants = [
        int(np.count_nonzero(component_pixels[:half_h, :half_w])),
        int(np.count_nonzero(component_pixels[:half_h, half_w:])),
        int(np.count_nonzero(component_pixels[half_h:, :half_w])),
        int(np.count_nonzero(component_pixels[half_h:, half_w:])),
    ]
    total = sum(quadrants)
    if total == 0:
        return MARK_NONE
    shares = [q / total for q in quadrants]

    # 红圈：中心空心、四象限均衡、外框近方形；兼容预处理后细环断裂的场景
    center_empty = component_pixels[half_h, half_w] == 0
    if (fill_ratio < 0.35 and center_empty and min(shares) >= 0.12
            and 0.7 <= w / h <= 1.4):
        return MARK_HALF

    # 光滑圆环：轮廓接近圆且实际红色像素填充率低（空心）
    if circularity >= 0.55 and fill_ratio < 0.35:
        return MARK_HALF

    if min(shares) >= 0.10:
        return MARK_WRONG
    return MARK_CORRECT


def detect_red_marks(
    image: np.ndarray,
    boxes: list[QuestionBox],
    header_ratio: float = HEADER_RATIO,
    layout: str = "single_column",
) -> list[MarkResult]:
    """检测题目框内的红笔批改痕迹。

    彩色卷按双区间 HSV 提取红色，过滤页眉与大面积红章后判定
    correct / wrong / half；黑白卷统一返回 none，交由人工标注。
    """
    if not boxes:
        return []

    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return [MarkResult(q.qid, MARK_NONE, 0) for q in boxes]

    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    elif image.ndim == 3 and image.shape[2] == 1:
        image = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)

    if not is_color_image(image):
        return [MarkResult(q.qid, MARK_NONE, 0) for q in boxes]

    mask = _red_mask(image)
    height = image.shape[0]
    header_bottom = int(height * header_ratio)
    if header_bottom > 0:
        mask[:header_bottom, :] = 0

    kernel = np.ones((3, 3), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)

    # 全局收集红色构件，再按「纵向题带」归属到题目：
    # 老师批改常写在题目右缘或卷边，按题目文字框裁剪会漏掉，必须整页找痕迹再分配。
    page_area = float(image.shape[0] * image.shape[1])
    hsv_image = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    components: list[tuple[float, float, str, int]] = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        local = mask[y:y + h, x:x + w]
        pixels = int(np.count_nonzero(local))
        if pixels < MIN_MARK_AREA:
            continue
        if pixels > page_area * MAX_PAGE_MARK_RATIO:
            # 超过整页 2% 的红色块多为印章或高亮，跳过
            continue
        # 饱和度/亮度门槛：红笔是纯红高饱和，肤色手指、红章、暗桌面都「红得不纯」
        selected = local > 0
        local_hsv = hsv_image[y:y + h, x:x + w]
        if float(local_hsv[..., 1][selected].mean()) < MIN_MARK_SATURATION:
            continue
        if float(local_hsv[..., 2][selected].mean()) < MIN_MARK_VALUE:
            continue
        label = _classify(local, contour)
        if label == MARK_NONE:
            continue
        components.append((x + w / 2.0, y + h / 2.0, label, pixels))

    def _bands(items: list[QuestionBox]) -> list[tuple[QuestionBox, float, float]]:
        ordered = sorted(items, key=lambda b: (b.y1 + b.y2) / 2.0)
        result: list[tuple[QuestionBox, float, float]] = []
        for index, box in enumerate(ordered):
            top = 0.0 if index == 0 else (ordered[index - 1].y2 + box.y1) / 2.0
            bottom = float(image.shape[0]) if index == len(ordered) - 1 else (box.y2 + ordered[index + 1].y1) / 2.0
            result.append((box, top, bottom))
        return result

    collected: dict[str, tuple[str, int]] = {box.qid: (MARK_NONE, 0) for box in boxes}

    def _containing_box(cx: float, cy: float, pool: list[QuestionBox]) -> QuestionBox | None:
        hits = [
            b
            for b in pool
            if min(b.x1, b.x2) <= cx <= max(b.x1, b.x2) and min(b.y1, b.y2) <= cy <= max(b.y1, b.y2)
        ]
        if not hits:
            return None
        return min(
            hits,
            key=lambda b: (cx - (b.x1 + b.x2) / 2.0) ** 2 + (cy - (b.y1 + b.y2) / 2.0) ** 2,
        )

    if layout == "double_column":
        # 双栏：先按列切分，再在列内按题带归属，避免左右栏目互相抢标记
        mid_x = image.shape[1] / 2.0
        left_boxes = [b for b in boxes if (b.x1 + b.x2) / 2.0 < mid_x]
        right_boxes = [b for b in boxes if (b.x1 + b.x2) / 2.0 >= mid_x]
        assignments: list[tuple[QuestionBox, str, int]] = []
        for cx, cy, label, pixels in components:
            column_boxes = left_boxes if cx < mid_x else right_boxes
            if not column_boxes:
                continue
            direct = _containing_box(cx, cy, column_boxes)
            if direct is not None:
                assignments.append((direct, label, pixels))
                continue
            column_bands = _bands(column_boxes)
            hit = [band for band in column_bands if band[1] <= cy < band[2]]
            pool = hit or column_bands
            box = min(pool, key=lambda band: abs((band[1] + band[2]) / 2.0 - cy))[0]
            assignments.append((box, label, pixels))
    else:
        bands = _bands(list(boxes))
        assignments = []
        for cx, cy, label, pixels in components:
            direct = _containing_box(cx, cy, list(boxes))
            if direct is not None:
                assignments.append((direct, label, pixels))
                continue
            candidates = [band for band in bands if band[1] <= cy < band[2]]
            if not candidates:
                # 落在题带分界线上时归给最近的一题，避免丢标记
                candidates = sorted(bands, key=lambda band: min(abs(cy - band[1]), abs(cy - band[2])))[:1]
            box = min(
                (band[0] for band in candidates),
                key=lambda b: 0.0 if min(b.x2, b.x1) <= cx <= max(b.x1, b.x2) else min(abs(cx - b.x1), abs(cx - b.x2)),
            )
            assignments.append((box, label, pixels))

    for box, label, pixels in assignments:
        current_label, current_area = collected.get(box.qid, (MARK_NONE, 0))
        merged = current_label
        if label == MARK_WRONG:
            merged = MARK_WRONG
        elif label == MARK_HALF and current_label != MARK_WRONG:
            merged = MARK_HALF
        elif label == MARK_CORRECT and current_label == MARK_NONE:
            merged = MARK_CORRECT
        collected[box.qid] = (merged, current_area + pixels)

    return [MarkResult(box.qid, *collected.get(box.qid, (MARK_NONE, 0))) for box in boxes]
