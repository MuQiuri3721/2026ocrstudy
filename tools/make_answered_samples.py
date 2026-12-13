"""在合成卷上补学生手写作答 + 红笔批改 + 参考答案，生成「有答案」的样本集。

目的：现有合成卷只有题面，没有学生作答与答案，无法评估「识别作答 / 判对错 / 归因」。
本脚本把三样东西补上，并写进 manifest：
    - studentAnswer（学生实际写的，字体模拟手写）
    - referenceAnswer（参考答案/正确解法）
    - mark / score（红笔标记与得分）

用法：
    python tools/make_answered_samples.py
    python tools/benchmark_vision.py --mode fast --manifest data/samples/papers/answered/manifest.json
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples" / "papers"
OUT_DIR = SAMPLES_DIR / "answered"
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\STKAITI.TTF",
]

# 每页每题的：学生作答、参考答案、红笔标记、得分（满分 6）
ANSWERS: dict[str, dict[str, dict]] = {
    "P03": {
        "Q1": {
            "student": "f'(x)=2x-4，x<2 递减，x>2 递增，最小值 f(2)=-1",
            "reference": "f'(x)=2x-4；(-∞,2) 递减，(2,+∞) 递增；最小值 f(2)=-1",
            "mark": "correct", "score": 6,
        },
        "Q2": {
            "student": "c^2=9+16-2·3·4·cos60°=13，c=√13",
            "reference": "c^2=a^2+b^2-2ab·cosC=9+16-12=13，c=√13",
            "mark": "correct", "score": 6,
        },
        "Q3": {
            "student": "a_n=2^n",
            "reference": "b_n=a_n+1，b_{n+1}=2b_n，b_1=2，故 a_n=2^n-1",
            "mark": "wrong", "score": 0,
        },
        "Q4": {
            "student": "配方得圆心 (2,-1)，半径 √5",
            "reference": "(x-2)^2+(y+1)^2=5，圆心 (2,-1)，半径 √5",
            "mark": "half", "score": 3,
        },
    },
    "P01": {
        "Q1": {
            "student": "f'(x)=2x-4，x<2 递减，x>2 递增，最小值 f(2)=-1",
            "reference": "f'(x)=2x-4；(-∞,2) 递减，(2,+∞) 递增；最小值 f(2)=-1",
            "mark": "correct", "score": 6,
        },
        "Q2": {
            "student": "c^2=9+16-2·3·4·cos60°=13，c=√13",
            "reference": "余弦定理 c^2=a^2+b^2-2ab·cosC=9+16-12=13，故 c=√13",
            "mark": "correct", "score": 6,
        },
        "Q3": {
            "student": "a_n=2^n",
            "reference": "b_n=a_n+1 得 b_{n+1}=2b_n，b_1=2，故 a_n=2^n-1",
            "mark": "wrong", "score": 0,
        },
        "Q4": {
            "student": "配方得 (x-2)^2+(y+1)^2=5，圆心 (2,-1)，半径 √5",
            "reference": "配方 (x-2)^2+(y+1)^2=5，圆心 (2,-1)，半径 √5",
            "mark": "correct", "score": 6,
        },
    },
}


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _draw_handwriting(base: Image.Image, text: str, box: tuple[int, int, int, int], rng: random.Random) -> None:
    """在题目框内（题干下方）逐行书写，每行单独旋转后贴回，避免整页旋转导致位移。"""
    x1, y1, x2, y2 = box
    width = x2 - x1 - 20
    height = y2 - y1
    font_size = max(18, int(base.size[1] * 0.0245))
    font = _load_font(font_size)
    line_gap = int(font_size * 1.42)

    lines: list[str] = []
    current = ""
    for char in text:
        probe = current + char
        if font.getlength(probe) > width and current:
            lines.append(current)
            current = char
        else:
            current = probe
    if current:
        lines.append(current)

    start_y = y1 + int(height * 0.54)
    max_lines = max(1, min(4, (y2 - start_y - 6) // line_gap))
    for index, line in enumerate(lines[:max_lines]):
        bounds = font.getbbox(line)
        text_w = int(bounds[2] - bounds[0]) + 12
        text_h = int(font_size * 1.7)
        layer = Image.new("RGBA", (max(text_w, 10), text_h), (0, 0, 0, 0))
        canvas = ImageDraw.Draw(layer)
        canvas.text((6, 2), line, font=font, fill=(26, 34, 70, 235))
        angle = rng.uniform(-1.8, 1.8)
        layer = layer.rotate(angle, resample=Image.BICUBIC, expand=True)
        indent = int(base.size[0] * 0.028) + rng.randint(0, 6)
        base.alpha_composite(layer, (x1 + indent, start_y + index * line_gap))


def _draw_mark(draw: ImageDraw.ImageDraw, mark: str, box: tuple[int, int, int, int], rng: random.Random) -> None:
    x1, y1, x2, y2 = box
    red = (206, 32, 32)
    cx = x2 - int((x2 - x1) * 0.06)
    cy = y2 - int((y2 - y1) * 0.18)
    size = max(18, int((y2 - y1) * 0.13))
    width = max(3, size // 7)

    if mark == "correct":
        draw.line([(cx - size, cy + int(size * 0.1)), (cx - int(size * 0.3), cy + int(size * 0.8))], fill=red, width=width)
        draw.line([(cx - int(size * 0.3), cy + int(size * 0.8)), (cx + size, cy - int(size * 0.9))], fill=red, width=width)
    elif mark == "wrong":
        draw.line([(cx - size, cy - size), (cx + size, cy + size)], fill=red, width=width)
        draw.line([(cx - size, cy + size), (cx + size, cy - size)], fill=red, width=width)
    elif mark == "half":
        margin = int(size * 0.5)
        draw.ellipse([cx - margin, cy - margin, cx + margin, cy + margin], outline=red, width=width)


def build() -> int:
    manifest = json.loads((SAMPLES_DIR / "manifest.json").read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261213)
    samples = []

    for sample in manifest["samples"]:
        page_id = sample["id"]
        if page_id not in ANSWERS:
            continue
        path = SAMPLES_DIR / sample["file"]
        base = Image.open(path).convert("RGBA")
        width, height = base.size
        draw = ImageDraw.Draw(base)
        page = sample["pages"][0]
        questions = []

        for question in page["questions"]:
            qid = question["qid"]
            answer = ANSWERS[page_id].get(qid)
            if not answer:
                questions.append(question)
                continue
            bx1, by1, bx2, by2 = question["bbox_n"]
            box = (int(bx1 * width), int(by1 * height), int(bx2 * width), int(by2 * height))
            _draw_handwriting(base, answer["student"], box, rng)
            _draw_mark(draw, answer["mark"], box, rng)
            item = dict(question)
            item.update(
                {
                    "mark": answer["mark"],
                    "score": answer["score"],
                    "fullScore": 6,
                    "studentAnswer": answer["student"],
                    "referenceAnswer": answer["reference"],
                }
            )
            questions.append(item)

        out_name = f"{page_id}_answered.png"
        base.convert("RGB").save(OUT_DIR / out_name)
        samples.append(
            {
                "id": f"{page_id}-answered",
                "file": f"answered/{out_name}",
                "pages": [{**{k: v for k, v in page.items() if k != "questions"}, "questions": questions}],
            }
        )
        print(f"{page_id}: {len(questions)} 题，含作答/答案/红笔 -> {out_name}")

    out_manifest = {
        "name": "answered-handwriting",
        "note": "合成卷补充学生手写作答、参考答案与红笔标记，用于评估作答识别与判分链路",
        "samples": samples,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(out_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"done: {len(samples)} pages -> {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(build())
