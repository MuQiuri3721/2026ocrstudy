#!/usr/bin/env python3
"""生成 10 份多形态合成高中数学试卷样本与真值标注 manifest。

覆盖：单栏清晰、双栏标准、轻微透视倾斜、暗角不均匀光照、页眉姓名密封线、
红色公章干扰、全黑白扫描件、红笔勾叉圈混合、多页 PDF、综合压力样本。
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PAGE_W, PAGE_H = 1000, 1414
DEFAULT_SEED = 20261210
SAMPLES_DIR = Path(__file__).resolve().parents[2] / "data" / "samples" / "papers"

FONT_CANDIDATES = (
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("C:/Windows/Fonts/simsun.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
)

QUESTION_BANK = (
    (
        "1. 已知函数 f(x)=x^2-4x+3。",
        "求单调区间与最小值。",
    ),
    (
        "2. 三角形 ABC 中，a=3，b=4。",
        "C=60 度，求边 c 的长度。",
    ),
    (
        "3. 数列 {a_n}：a_1=1。",
        "a_{n+1}=2a_n+1，求通项公式。",
    ),
    (
        "4. 求圆 x^2+y^2-4x+2y=0。",
        "求圆心与半径。",
    ),
    (
        "5. 从 5 名同学中选 3 人参赛。",
        "共有多少种选法？",
    ),
    (
        "6. 已知 sinA=3/5，A 为锐角。",
        "求 cos(A+45 度) 的值。",
    ),
)

SINGLE_COLUMN = "single_column"
DOUBLE_COLUMN = "double_column"

_FONT_CACHE: dict[int, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def _font(size: int):
    if size not in _FONT_CACHE:
        loaded = None
        for candidate in FONT_CANDIDATES:
            if candidate.exists():
                loaded = ImageFont.truetype(str(candidate), size)
                break
        _FONT_CACHE[size] = loaded or ImageFont.load_default()
    return _FONT_CACHE[size]


def _norm_bbox(bbox: tuple[float, float, float, float]) -> list[float]:
    x1, y1, x2, y2 = bbox
    return [
        round(x1 / PAGE_W, 6),
        round(y1 / PAGE_H, 6),
        round(x2 / PAGE_W, 6),
        round(y2 / PAGE_H, 6),
    ]


def _draw_mark(image: np.ndarray, mark: str, cx: int, cy: int) -> None:
    red = (0, 0, 255)
    if mark == "wrong":
        cv2.line(image, (cx - 26, cy - 26), (cx + 26, cy + 26), red, 6, cv2.LINE_AA)
        cv2.line(image, (cx + 26, cy - 26), (cx - 26, cy + 26), red, 6, cv2.LINE_AA)
    elif mark == "correct":
        points = np.array([[cx - 28, cy], [cx - 8, cy + 20], [cx + 30, cy - 30]], np.int32)
        cv2.polylines(image, [points], False, red, 6, cv2.LINE_AA)
    elif mark == "half":
        cv2.circle(image, (cx, cy), 24, red, 4, cv2.LINE_AA)


def _draw_stamp(image: np.ndarray) -> None:
    overlay = image.copy()
    cv2.circle(overlay, (820, 1335), 110, (0, 0, 220), 12, cv2.LINE_AA)
    cv2.circle(overlay, (820, 1335), 84, (0, 0, 220), 4, cv2.LINE_AA)
    cv2.putText(overlay, "JWC", (768, 1348), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 220), 4, cv2.LINE_AA)
    cv2.addWeighted(overlay, 0.55, image, 0.45, 0, image)


def build_page(
    layout: str = SINGLE_COLUMN,
    marks: dict[str, str] | None = None,
    header: bool = True,
    stamp: bool = False,
) -> tuple[np.ndarray, dict]:
    """绘制一页试卷，返回 BGR 图与真值（文本行、题目框、批改标记）。"""
    marks = marks or {}
    image = Image.new("RGB", (PAGE_W, PAGE_H), (255, 255, 255))
    draw = ImageDraw.Draw(image)

    if header:
        header_font = _font(22)
        draw.text(
            (60, 28),
            "姓名：张同学    学号：20260001    班级：高三(2)班",
            font=header_font,
            fill=(20, 20, 20),
        )
        draw.line((60, 78, 760, 78), fill=(120, 120, 120), width=2)
        seal_font = _font(20)
        for index, char in enumerate("密封线内不要答题"):
            draw.text((972, 180 + index * 34), char, font=seal_font, fill=(60, 60, 60))

    title_font = _font(34)
    title = "2026 学年第一学期 高三数学随堂检测"
    title_box = draw.textbbox((0, 0), title, font=title_font)
    draw.text(
        ((PAGE_W - (title_box[2] - title_box[0])) / 2, 124),
        title,
        font=title_font,
        fill=(10, 10, 10),
    )

    question_font = _font(24)
    columns = [(70, 930)] if layout == SINGLE_COLUMN else [(60, 470), (530, 940)]
    per_column = 4 if layout == SINGLE_COLUMN else 3
    row_gap = 250 if layout == SINGLE_COLUMN else 380
    box_height = 215 if layout == SINGLE_COLUMN else 340

    lines_truth: list[dict] = []
    questions_truth: list[dict] = []
    q_index = 0
    for x0, x1 in columns:
        for row in range(per_column):
            q_index += 1
            line1, line2 = QUESTION_BANK[q_index - 1]
            top = 210 + row * row_gap
            for line_index, text in enumerate((line1, line2)):
                text_top = top + 18 + line_index * 56
                draw.text((x0 + 18, text_top), text, font=question_font, fill=(25, 25, 25))
                text_box = draw.textbbox((x0 + 18, text_top), text, font=question_font)
                lines_truth.append({"text": text, "bbox_n": _norm_bbox(text_box)})
            qid = f"Q{q_index}"
            questions_truth.append(
                {
                    "qid": qid,
                    "bbox_n": _norm_bbox((x0, top, x1, top + box_height)),
                    "mark": marks.get(qid, "none"),
                }
            )

    bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    for question in questions_truth:
        mark = question["mark"]
        if mark == "none":
            continue
        x1n, y1n, x2n, y2n = question["bbox_n"]
        x1, y1, x2, y2 = int(x1n * PAGE_W), int(y1n * PAGE_H), int(x2n * PAGE_W), int(y2n * PAGE_H)
        _draw_mark(bgr, mark, x2 - 62, y1 + int((y2 - y1) * 0.62))

    if stamp:
        _draw_stamp(bgr)

    page_truth = {
        "page_no": 1,
        "image_size": [PAGE_W, PAGE_H],
        "layout": layout,
        "lines": lines_truth,
        "questions": questions_truth,
        "evaluate_marks": True,
    }
    return bgr, page_truth


def _apply_vignette(image: np.ndarray, strength: float = 0.55) -> np.ndarray:
    height, width = image.shape[:2]
    yy, xx = np.mgrid[0:height, 0:width]
    distance = np.sqrt(((xx - width / 2) / (width / 2)) ** 2 + ((yy - height / 2) / (height / 2)) ** 2)
    distance = distance / float(distance.max())
    factor = (1.0 - strength * distance**2)[..., None]
    return np.clip(image.astype(np.float32) * factor, 0, 255).astype(np.uint8)


def _to_photo(
    image: np.ndarray,
    rng: np.random.Generator,
    background: tuple[int, int, int] = (105, 108, 112),
) -> np.ndarray:
    canvas_h, canvas_w = 1650, 1200
    canvas = np.full((canvas_h, canvas_w, 3), background, np.uint8)
    source = np.float32(
        [[0, 0], [PAGE_W - 1, 0], [PAGE_W - 1, PAGE_H - 1], [0, PAGE_H - 1]]
    )
    target = np.float32([[120, 95], [1115, 65], [1148, 1558], [72, 1592]])
    matrix = cv2.getPerspectiveTransform(source, target)
    warped = cv2.warpPerspective(image, matrix, (canvas_w, canvas_h))
    mask = cv2.warpPerspective(
        np.full((PAGE_H, PAGE_W), 255, np.uint8), matrix, (canvas_w, canvas_h)
    )
    canvas[mask > 0] = warped[mask > 0]
    noise = rng.normal(0, 3.0, canvas.shape)
    return np.clip(canvas.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def _to_grayscale_scan(image: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    noise = rng.normal(0, 3.0, gray.shape)
    gray = np.clip(gray.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return cv2.GaussianBlur(gray, (3, 3), 0)


def _save_png(path: Path, image: np.ndarray) -> None:
    ok, buffer = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError(f"failed to encode {path}")
    path.write_bytes(buffer.tobytes())


def _save_pdf(path: Path, pages: list[np.ndarray]) -> None:
    frames = [Image.fromarray(cv2.cvtColor(page, cv2.COLOR_BGR2RGB)) for page in pages]
    frames[0].save(
        str(path),
        "PDF",
        resolution=150.0,
        save_all=True,
        append_images=frames[1:],
    )


def generate(out_dir: Path = SAMPLES_DIR, seed: int = DEFAULT_SEED) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    samples: list[dict] = []

    def add_sample(
        sample_id: str,
        filename: str,
        fmt: str,
        pages: list[dict],
        color: bool,
        expect_warp: bool = False,
        vignette: bool = False,
        header: bool = True,
        stamp: bool = False,
    ) -> None:
        for index, page in enumerate(pages, start=1):
            page["page_no"] = index
        samples.append(
            {
                "id": sample_id,
                "file": filename,
                "format": fmt,
                "color": color,
                "expect_warp": expect_warp,
                "vignette": vignette,
                "header": header,
                "stamp": stamp,
                "pages": pages,
            }
        )

    page, truth = build_page(SINGLE_COLUMN)
    _save_png(out_dir / "P01_single_clear.png", page)
    add_sample("P01", "P01_single_clear.png", "png", [truth], color=True)

    page, truth = build_page(
        DOUBLE_COLUMN, marks={"Q1": "wrong", "Q2": "correct", "Q3": "half"}, header=False
    )
    _save_png(out_dir / "P02_double_standard.png", page)
    add_sample("P02", "P02_double_standard.png", "png", [truth], color=True, header=False)

    page, truth = build_page(SINGLE_COLUMN)
    _save_png(out_dir / "P03_perspective_tilt.png", _to_photo(page, rng))
    add_sample("P03", "P03_perspective_tilt.png", "png", [truth], color=True, expect_warp=True)

    page, truth = build_page(SINGLE_COLUMN)
    _save_png(out_dir / "P04_vignette_lighting.png", _apply_vignette(page))
    add_sample("P04", "P04_vignette_lighting.png", "png", [truth], color=True, vignette=True)

    page, truth = build_page(SINGLE_COLUMN)
    _save_png(out_dir / "P05_header_seal_line.png", page)
    add_sample("P05", "P05_header_seal_line.png", "png", [truth], color=True)

    page, truth = build_page(SINGLE_COLUMN, stamp=True)
    _save_png(out_dir / "P06_red_stamp.png", page)
    add_sample("P06", "P06_red_stamp.png", "png", [truth], color=True, stamp=True)

    page, truth = build_page(SINGLE_COLUMN)
    _save_png(out_dir / "P07_bw_scan.png", _to_grayscale_scan(page, rng))
    add_sample("P07", "P07_bw_scan.png", "png", [truth], color=False)

    page, truth = build_page(
        SINGLE_COLUMN,
        marks={"Q1": "wrong", "Q2": "correct", "Q3": "half", "Q4": "none"},
    )
    _save_png(out_dir / "P08_red_marks_mix.png", page)
    add_sample("P08", "P08_red_marks_mix.png", "png", [truth], color=True)

    pdf_pages: list[np.ndarray] = []
    pdf_truths: list[dict] = []
    page, truth = build_page(SINGLE_COLUMN)
    pdf_pages.append(page)
    pdf_truths.append(truth)
    page, truth = build_page(
        DOUBLE_COLUMN, marks={"Q1": "correct", "Q2": "wrong", "Q3": "half"}
    )
    pdf_pages.append(page)
    pdf_truths.append(truth)
    page, truth = build_page(SINGLE_COLUMN)
    pdf_pages.append(page)
    pdf_truths.append(truth)
    _save_pdf(out_dir / "P09_multipage.pdf", pdf_pages)
    add_sample("P09", "P09_multipage.pdf", "pdf", pdf_truths, color=True)

    page, truth = build_page(
        DOUBLE_COLUMN, marks={"Q1": "wrong", "Q3": "half"}
    )
    stress = _apply_vignette(page, strength=0.4)
    stress = _to_photo(stress, rng, background=(55, 58, 62))
    _save_png(out_dir / "P10_stress_combo.png", stress)
    add_sample(
        "P10", "P10_stress_combo.png", "png", [truth], color=True, expect_warp=True, vignette=True
    )

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "generator": "ai-service/scripts/generate_sample_papers.py",
        "seed": seed,
        "page_size": [PAGE_W, PAGE_H],
        "samples": samples,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="生成多形态合成试卷样本包")
    parser.add_argument("--out", type=Path, default=SAMPLES_DIR)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    manifest = generate(args.out, args.seed)
    total_pages = sum(len(sample["pages"]) for sample in manifest["samples"])
    print(f"generated {len(manifest['samples'])} samples / {total_pages} pages -> {args.out}")
    for sample in manifest["samples"]:
        print(f"  {sample['id']} {sample['file']} pages={len(sample['pages'])}")


if __name__ == "__main__":
    main()
