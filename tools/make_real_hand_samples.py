"""用真实手写笔迹（CROHME 2019）替换合成作答，生成"真人笔迹"试卷样本。

说明：底卷版式仍是合成卷，但作答区域的手写字迹来自 CROHME 2019 真人书写，
ground truth 直接取该笔迹对应的 LaTeX 标注，因此"图上写的是什么"与"GT 写的是什么"一致。
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PAPERS = ROOT / "data" / "samples" / "papers"
OUT = PAPERS / "real_hand"
PKL = ROOT / "data" / "external" / "crohme" / "extracted" / "crohme" / "2019" / "images.pkl"
CAPTION = ROOT / "data" / "external" / "crohme" / "extracted" / "crohme" / "2019" / "caption.txt"

# 每题挑一条内容与题目方向接近的真实笔迹（键来自 CROHME 2019 images.pkl）
PICKS = {
    "Q1": "UN19_1046_em_663",
    "Q2": "UN19_1011_em_156",
    "Q3": "UN19wb_1119_em_1169",
    "Q4": "UN19_1004_em_49",
}
MARKS = {"Q1": "wrong", "Q2": "correct", "Q3": "correct", "Q4": "wrong"}


def load_captions() -> dict[str, str]:
    table: dict[str, str] = {}
    for line in CAPTION.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        key, _, label = line.partition("\t")
        if not label:
            key, _, label = line.partition(" ")
        table[key.strip()] = label.strip()
    return table


def ink_to_rgba(array: np.ndarray) -> Image.Image:
    gray = array.astype(np.int16)
    if gray.max() <= 1:  # 0/1 二值
        gray = gray * 255
    alpha = gray  # CROHME 为白笔画黑底：灰度越大越像笔迹
    rgb = np.zeros((*gray.shape, 3), dtype=np.uint8)
    rgb[..., 0] = 28
    rgb[..., 1] = 28
    rgb[..., 2] = 32
    rgba = np.dstack([rgb, alpha.astype(np.uint8)])
    return Image.fromarray(rgba, mode="RGBA")


def crop_content(image: Image.Image) -> Image.Image:
    bbox = image.getbbox()
    return image.crop(bbox) if bbox else image


def draw_mark(draw: ImageDraw.ImageDraw, kind: str, cx: int, cy: int, size: int = 46) -> None:
    red = (214, 46, 38)
    width = 5
    if kind == "correct":
        draw.line([(cx - size // 2, cy), (cx - size // 6, cy + size // 3), (cx + size // 2, cy - size // 3)],
                  fill=red, width=width, joint="curve")
    elif kind == "wrong":
        draw.line([(cx - size // 2, cy - size // 3), (cx + size // 2, cy + size // 3)], fill=red, width=width)
        draw.line([(cx - size // 2, cy + size // 3), (cx + size // 2, cy - size // 3)], fill=red, width=width)
    else:
        draw.ellipse([cx - size // 3, cy - size // 3, cx + size // 3, cy + size // 3], outline=red, width=width)


def render(base_name: str, boxes: dict[str, list[float]], inks: dict[str, Image.Image]) -> Path:
    base = Image.open(PAPERS / base_name).convert("RGB")
    width, height = base.size
    for qid, box in boxes.items():
        x1, y1, x2, y2 = box
        ink = inks[qid]
        target_h = int((y2 - y1) * 0.32)
        ratio = target_h / ink.height
        ink = ink.resize((max(1, int(ink.width * ratio)), target_h), Image.LANCZOS)
        max_w = int((x2 - x1) * 0.86)
        if ink.width > max_w:
            ratio = max_w / ink.width
            ink = ink.resize((max_w, max(1, int(ink.height * ratio))), Image.LANCZOS)
        px = int(x1 + (x2 - x1) * 0.05)
        py = int(y1 + (y2 - y1) * 0.60)
        base.paste(ink, (px, py), ink)

    draw = ImageDraw.Draw(base)
    for qid, box in boxes.items():
        x1, y1, x2, y2 = box
        draw_mark(draw, MARKS[qid], int(x2 - (x2 - x1) * 0.06), int((y1 + y2) / 2))

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{Path(base_name).stem}_real.png"
    base.save(path)
    return path


def main() -> int:
    manifest_path = PAPERS / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    captions = load_captions()
    raw = pickle.loads(PKL.read_bytes())

    inks: dict[str, Image.Image] = {}
    for qid, key in PICKS.items():
        if key not in raw:
            raise SystemExit(f"missing ink {key}")
        inks[qid] = crop_content(ink_to_rgba(raw[key]))

    rendered = []
    for sample in manifest["samples"]:
        if sample["id"] not in {"P01", "P03"}:
            continue
        page = sample["pages"][0]
        boxes = {q["qid"]: q["bbox_n"] for q in page["questions"]}
        boxes = {k: [v[0] * 1000, v[1] * 1414, v[2] * 1000, v[3] * 1414] for k, v in boxes.items()}
        path = render(sample["file"], boxes, inks)
        sample["pages"][0]["questions"] = [
            {
                **q,
                "studentAnswer": captions.get(PICKS[q["qid"]], ""),
                "referenceAnswer": captions.get(PICKS[q["qid"]], ""),
                "mark": MARKS[q["qid"]],
                "score": 6 if MARKS[q["qid"]] == "correct" else 0,
                "fullScore": 6,
                "inkSource": f"CROHME2019:{PICKS[q['qid']]}",
            }
            for q in sample["pages"][0]["questions"]
        ]
        sample["file"] = str(Path(path).relative_to(PAPERS))
        rendered.append(sample)

    out_manifest = {
        "version": 1,
        "note": "作答为 CROHME 2019 真人笔迹，GT 取该笔迹的 LaTeX 标注",
        "samples": rendered,
    }
    (OUT / "manifest.json").write_text(json.dumps(out_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"rendered {len(rendered)} pages -> {OUT}")
    for sample in rendered:
        print(sample["id"], sample["file"], [q["studentAnswer"] for q in sample["pages"][0]["questions"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
