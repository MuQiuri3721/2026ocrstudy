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
MAX_MARK_AREA_RATIO = 0.25
HEADER_RATIO = 0.08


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

    results: list[MarkResult] = []
    for box in boxes:
        x1 = max(0, min(box.x1, box.x2))
        y1 = max(0, min(box.y1, box.y2))
        x2 = max(box.x1, box.x2)
        y2 = max(box.y1, box.y2)
        roi = mask[y1:y2, x1:x2]
        if roi.size == 0:
            results.append(MarkResult(box.qid, MARK_NONE, 0))
            continue

        box_area = float((x2 - x1) * (y2 - y1))
        contours, _ = cv2.findContours(roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best = MARK_NONE
        red_area = 0
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            local = roi[y:y + h, x:x + w]
            pixel_count = int(np.count_nonzero(local))
            if pixel_count < MIN_MARK_AREA:
                continue
            if pixel_count > box_area * MAX_MARK_AREA_RATIO:
                # 大面积红色区域多为印章或页眉装饰，跳过
                continue
            label = _classify(local, contour)
            red_area += pixel_count
            if label == MARK_WRONG:
                best = MARK_WRONG
            elif label == MARK_HALF and best != MARK_WRONG:
                best = MARK_HALF
            elif label == MARK_CORRECT and best == MARK_NONE:
                best = MARK_CORRECT

        results.append(MarkResult(box.qid, best, red_area))

    return results
