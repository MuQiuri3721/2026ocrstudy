"""生成"手写卷"测试样本：在干净试卷上叠加手写作答与红笔批改。

用途：验证 OCR 对真实手写场景的处理能力（题干是否被作答污染、
作答内容能否被识别、红笔批改能否判对错）。
"""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "data" / "samples" / "papers"
BASE = SAMPLES / "P01_single_clear.png"

FONT_PATH = r"C:\Windows\Fonts\simkai.ttf"
INK = (28, 32, 42)

ANSWERS = [
    (300, "f'(x)=2x-4，x<2 递减，x>2 递增，最小值 f(2)=-1"),
    (600, "由余弦定理 c²=9+16-2·3·4·cos60°=13，c=√13"),
    (830, "a_{n+1}+1=2(a_n+1)，故 a_n=2^n-1"),
    (1050, "配方得 (x-2)²+(y+1)²=5，圆心(2,-1)，半径√5"),
]
MARKS = [(1, "correct", 812), (2, "correct", 838), (3, "wrong", 606), (4, "wrong", 806)]


def handwritten_line(img: Image.Image, xy: tuple[int, int], text: str, size: int = 30) -> None:
    """按字符逐个绘制并施加轻微抖动与倾斜，模拟真实手写。"""
    font = ImageFont.truetype(FONT_PATH, size)
    x, y = xy
    for ch in text:
        layer = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        draw.text((size // 2, size // 2), ch, font=font, fill=INK + (255,))
        layer = layer.rotate(random.uniform(-6, 6), resample=Image.BICUBIC)
        jitter_y = random.randint(-3, 3)
        img.paste(layer, (x, y + jitter_y), layer)
        x += int(font.getlength(ch) * random.uniform(0.92, 1.08))


def draw_mark(img: Image.Image, kind: str, cx: int, cy: int) -> None:
    draw = ImageDraw.Draw(img)
    red = (200, 34, 34)
    width = 7
    if kind == "correct":
        draw.line([(cx - 22, cy), (cx - 6, cy + 18)], fill=red, width=width)
        draw.line([(cx - 6, cy + 18), (cx + 26, cy - 22)], fill=red, width=width)
    else:
        draw.line([(cx - 20, cy - 18), (cx + 20, cy + 18)], fill=red, width=width)
        draw.line([(cx + 20, cy - 18), (cx - 20, cy + 18)], fill=red, width=width)


def main() -> None:
    random.seed(20261212)
    img = Image.open(BASE).convert("RGB")
    for (y, answer), (qid, kind, mx) in zip(ANSWERS, MARKS):
        handwritten_line(img, (110, y), answer)
        draw_mark(img, kind, mx, y + 8)
    out = SAMPLES / "H01_handwritten.png"
    img.save(out)
    print(f"saved {out} {img.size}")


if __name__ == "__main__":
    main()
