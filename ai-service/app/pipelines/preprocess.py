from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class MaskBox:
    """脱敏遮盖区域（原图像素坐标）。"""

    x1: int
    y1: int
    x2: int
    y2: int
    reason: str


@dataclass
class PreprocessResult:
    processed: np.ndarray
    masked: np.ndarray
    masks: list[MaskBox]
    warped: bool
    raw_size: tuple[int, int]
    processed_size: tuple[int, int]


def _as_bgr(image: np.ndarray | None) -> np.ndarray:
    """把空图/灰度/四通道图归一为三通道 BGR，空图降级为 10x10 白图。"""
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return np.full((10, 10, 3), 255, dtype=np.uint8)
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.ndim == 3 and image.shape[2] == 1:
        return cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    if image.ndim == 3 and image.shape[2] == 3:
        return image
    return np.full((10, 10, 3), 255, dtype=np.uint8)


def order_points(points: np.ndarray) -> np.ndarray:
    """把任意顺序的四个点整理为 左上、右上、右下、左下。"""
    rect = np.zeros((4, 2), dtype=np.float32)
    coordinate_sum = points.sum(axis=1)
    rect[0] = points[np.argmin(coordinate_sum)]
    rect[2] = points[np.argmax(coordinate_sum)]
    diff = np.diff(points, axis=1)
    rect[1] = points[np.argmin(diff)]
    rect[3] = points[np.argmax(diff)]
    return rect


def detect_document_quad(image: np.ndarray, min_area_ratio: float = 0.3) -> np.ndarray | None:
    """检测画面中的纸张四边形；失败返回 None，由调用方决定是否跳过矫正。"""
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        return None
    image = _as_bgr(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    # 暗角照片的纸张边缘梯度较弱，Canny 结果可能断续；闭运算连接断点后再找轮廓
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    image_area = image.shape[0] * image.shape[1]
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        if cv2.contourArea(contour) < image_area * min_area_ratio:
            continue
        perimeter = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            return order_points(approx.reshape(4, 2).astype(np.float32))
    return None


def warp_document(image: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """透视矫正到正视图。"""
    top_left, top_right, bottom_right, bottom_left = order_points(quad)
    width = int(max(np.linalg.norm(bottom_right - bottom_left), np.linalg.norm(top_right - top_left)))
    height = int(max(np.linalg.norm(top_right - bottom_right), np.linalg.norm(top_left - bottom_left)))
    width = max(width, 1)
    height = max(height, 1)
    destination = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype=np.float32
    )
    matrix = cv2.getPerspectiveTransform(
        np.array([top_left, top_right, bottom_right, bottom_left], dtype=np.float32), destination
    )
    return cv2.warpPerspective(image, matrix, (width, height))


def normalize_illumination(image: np.ndarray) -> np.ndarray:
    """光照归一：背景估计除法去阴影 + CLAHE 增强局部对比度。"""
    lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    background = cv2.GaussianBlur(l_channel, (0, 0), 30)
    flattened = cv2.divide(l_channel, background, scale=255)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(flattened)
    return cv2.cvtColor(cv2.merge([enhanced, a_channel, b_channel]), cv2.COLOR_LAB2BGR)


def denoise(image: np.ndarray) -> np.ndarray:
    return cv2.bilateralFilter(image, 5, 50, 50)


def mask_pii(
    image: np.ndarray,
    header_ratio: float = 0.08,
    side_ratio: float = 0.10,
    fill: int = 255,
) -> tuple[np.ndarray, list[MaskBox]]:
    """遮盖页眉姓名/学号与右侧密封线竖条，返回脱敏图与遮盖框。

    side_ratio 从 0.03 调至 0.10：密封线区域（"密封线内不要答题"）垂直排列
    在图像最右 8–10% 区域，遮罩后 PaddleOCR 不再把单字（密/封/线/内...）
    拆成独立 block 粘进题目 cluster，同时也符合脱敏目标。
    """
    height, width = image.shape[:2]
    masked = image.copy()
    boxes: list[MaskBox] = []

    header_height = int(height * header_ratio)
    if header_height > 0:
        masked[:header_height, :] = fill
        boxes.append(MaskBox(0, 0, width, header_height, "header"))

    side_width = int(width * side_ratio)
    if side_width > 0:
        x_start = width - side_width
        masked[:, x_start:] = fill
        boxes.append(MaskBox(x_start, 0, width, height, "sealing_line"))

    return masked, boxes


def preprocess(image: np.ndarray, do_warp: bool = True) -> PreprocessResult:
    """完整预处理：矫正 → 光照归一 → 去噪 → 脱敏。

    processed 供本地分析（不含遮盖），masked 供外呼 API（含遮盖）。
    """
    image = _as_bgr(image)
    raw_height, raw_width = image.shape[:2]
    quad = detect_document_quad(image) if do_warp else None
    warped = quad is not None
    base = warp_document(image, quad) if warped else image

    processed = denoise(normalize_illumination(base))
    masked, masks = mask_pii(processed)

    return PreprocessResult(
        processed=processed,
        masked=masked,
        masks=masks,
        warped=warped,
        raw_size=(raw_width, raw_height),
        processed_size=(processed.shape[1], processed.shape[0]),
    )
