"""把已有合成卷做成「手机拍摄」退化变体：旋转、透视、阴影、模糊。

用途：检验预处理（矫正/去阴影/二值化）在真实拍摄条件下的鲁棒性。
GT 包围盒随图像一起做单应变换，保证评分口径不变。

用法：
    python tools/make_capture_samples.py                # 生成到 data/samples/papers/capture
    python tools/benchmark_vision.py --mode fast --manifest data/samples/papers/capture/manifest.json
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples" / "papers"
OUT_DIR = SAMPLES_DIR / "capture"

VARIANTS = [
    # (后缀, 旋转角度, 透视强度, 阴影强度, 模糊核, 噪声)
    ("tilt", 6.0, 0.0, 0.25, 0, 3),
    ("persp", 2.0, 0.055, 0.35, 0, 4),
    ("shadow", -3.0, 0.02, 0.72, 0, 5),
    ("blur", 1.0, 0.01, 0.20, 3, 6),
]


def _rotate_matrix(h: int, w: int, angle_deg: float) -> np.ndarray:
    """绕中心旋转，画布稍微放大避免切角。"""
    center = (w / 2.0, h / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle_deg, 1.0)
    matrix[0, 2] += w * 0.02
    matrix[1, 2] += h * 0.02
    return matrix


def _perspective_dst(h: int, w: int, strength: float, rng: random.Random) -> np.ndarray:
    jx = w * strength
    jy = h * strength
    return np.float32(
        [
            [rng.uniform(0, jx), rng.uniform(0, jy)],
            [w - rng.uniform(0, jx), rng.uniform(0, jy * 0.6)],
            [w - rng.uniform(0, jx * 0.4), h - rng.uniform(0, jy)],
            [rng.uniform(0, jx * 0.6), h - rng.uniform(0, jy)],
        ]
    )


def _apply_shadow(image: np.ndarray, strength: float, rng: random.Random) -> np.ndarray:
    h, w = image.shape[:2]
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    angle = rng.uniform(0.2, 1.2)
    axis = x * math.cos(angle) + y * math.sin(angle)
    axis = (axis - axis.min()) / max(axis.max() - axis.min(), 1e-6)
    field = 1.0 - strength * axis
    if rng.random() < 0.5:
        field = np.minimum(field, 1.0 - strength * 0.7 * (axis > 0.75))
    rgb = (image.astype(np.float32) * field[..., None]).clip(0, 255).astype(np.uint8)
    return rgb


def _transform_boxes(boxes: list[list[float]], matrix: np.ndarray, w: int, h: int) -> list[list[float]]:
    out = []
    for box in boxes:
        if not box or len(box) != 4:
            continue
        x1, y1, x2, y2 = box
        pts = np.float32(
            [
                [x1 * w, y1 * h],
                [x2 * w, y1 * h],
                [x2 * w, y2 * h],
                [x1 * w, y2 * h],
            ]
        )
        moved = cv2.perspectiveTransform(pts.reshape(1, -1, 2), matrix)[0]
        nx1 = float(np.clip(moved[:, 0].min() / w, 0, 1))
        ny1 = float(np.clip(moved[:, 1].min() / h, 0, 1))
        nx2 = float(np.clip(moved[:, 0].max() / w, 0, 1))
        ny2 = float(np.clip(moved[:, 1].max() / h, 0, 1))
        out.append([round(nx1, 4), round(ny1, 4), round(nx2, 4), round(ny2, 4)])
    return out


def build() -> dict:
    source_manifest = json.loads((SAMPLES_DIR / "manifest.json").read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    samples = []
    rng = random.Random(20261213)
    for sample in source_manifest["samples"]:
        path = SAMPLES_DIR / sample["file"]
        image = cv2.imread(str(path))
        if image is None:
            continue
        h, w = image.shape[:2]
        page = sample["pages"][0]
        # 统一成单应矩阵：旋转后再叠加透视抖动
        rot = _rotate_matrix(h, w, 0.0)
        for suffix, angle, strength, shadow, blur, seed in VARIANTS:
            rng.seed(seed + abs(hash(sample["id"])) % 1000)
            rot = _rotate_matrix(h, w, angle)
            dst = _perspective_dst(h, w, strength, rng) if strength > 0 else np.float32(
                [[0, 0], [w, 0], [w, h], [0, h]]
            )
            src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
            rot_h = np.vstack([rot, [0, 0, 1]])
            rot_quad = cv2.perspectiveTransform(src.reshape(1, -1, 2), rot_h)[0]
            homography = cv2.getPerspectiveTransform(rot_quad.astype(np.float32), dst)
            warped = cv2.warpPerspective(image, homography, (w, h), borderValue=(245, 245, 245))
            if shadow > 0:
                warped = _apply_shadow(warped, shadow, rng)
            if blur > 0:
                warped = cv2.GaussianBlur(warped, (blur * 2 + 1, blur * 2 + 1), 0)
            noise = np.random.default_rng(seed).normal(0, 3.0, warped.shape).astype(np.float32)
            warped = np.clip(warped.astype(np.float32) + noise, 0, 255).astype(np.uint8)

            new_id = f"{sample['id']}-{suffix}"
            new_file = f"{sample['id']}_{suffix}.png"
            cv2.imwrite(str(OUT_DIR / new_file), warped)

            transformed = _transform_boxes([q.get("bbox_n") for q in page["questions"]], homography, w, h)
            questions = []
            for index, question in enumerate(page["questions"]):
                item = dict(question)
                if index < len(transformed):
                    item["bbox_n"] = transformed[index]
                questions.append(item)
            samples.append(
                {
                    "id": new_id,
                    "file": f"capture/{new_file}",
                    "pages": [
                        {
                            **{k: v for k, v in page.items() if k != "questions"},
                            "questions": questions,
                        }
                    ],
                }
            )
            print(f"{new_id}: {w}x{h} angle={angle} persp={strength} shadow={shadow} blur={blur}")

    manifest = {
        "name": "capture-degraded",
        "note": "由合成卷经旋转/透视/阴影/模糊生成，用于检验拍摄条件下的鲁棒性",
        "samples": samples,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done: {len(samples)} variants -> {OUT_DIR}")
    return manifest


if __name__ == "__main__":
    sys.exit(0 if build() else 1)
