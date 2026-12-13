"""用真实手写中文（CASIA-HWDB2-line）测 OCR 字符识别率。

数据：Teklia/CASIA-HWDB2-line（HF 镜像），行级真实手写 + 文本标注。
做法：逐行送本地 RapidOCR，与标注做字符级召回，得到"真人手写中文识别率"。
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import duckdb
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from app.pipelines.ocr_adapter import RapidOcrAdapter  # noqa: E402

PARQUET = ROOT / "data" / "external" / "casia" / "test.parquet"
OUT_DIR = ROOT / "data" / "benchmark"
PAGE_DIR = ROOT / "data" / "samples" / "papers" / "real_hand_text"


def char_recall(gt: str, pred: str) -> float:
    gt = "".join(gt.split())
    pred = "".join(pred.split())
    if not gt:
        return 0.0
    hit = sum(1 for ch in gt if ch in pred)
    return hit / len(gt)


def load_lines(limit: int = 30) -> list[tuple[str, bytes]]:
    con = duckdb.connect()
    rows = con.execute(
        f"SELECT text, image.bytes AS b FROM read_parquet('{PARQUET.as_posix()}') "
        "WHERE length(text) BETWEEN 12 AND 40 LIMIT ?",
        [limit],
    ).fetchall()
    return [(text, blob) for text, blob in rows]


def compose_page(lines: list[tuple[str, bytes]], path: Path) -> None:
    page = Image.new("RGB", (1000, 1414), "white")
    y = 120
    for text, blob in lines:
        img = Image.open(io.BytesIO(blob)).convert("L")
        target_h = 90
        ratio = target_h / img.height
        img = img.resize((max(1, int(img.width * ratio)), target_h), Image.LANCZOS)
        if img.width > 860:
            ratio = 860 / img.width
            img = img.resize((860, max(1, int(img.height * ratio))), Image.LANCZOS)
        page.paste(img, (90, y))
        y += 150
    path.parent.mkdir(parents=True, exist_ok=True)
    page.save(path)


def main() -> int:
    adapter = RapidOcrAdapter()
    lines = load_lines(30)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PAGE_DIR.mkdir(parents=True, exist_ok=True)

    compose_page(lines[:5], PAGE_DIR / "handwriting_text_page1.png")

    rows = []
    for index, (text, blob) in enumerate(lines):
        line_path = PAGE_DIR / f"line_{index:02d}.png"
        Image.open(io.BytesIO(blob)).convert("L").save(line_path)
        result = adapter.parse(str(line_path))
        pred = " ".join(block.text for block in result.blocks)
        score = char_recall(text, pred)
        rows.append({"index": index, "gt": text, "pred": pred, "char_recall": round(score, 4)})
        print(f"{index:02d} {score:.2f} gt={text[:22]} pred={pred[:22]}")

    recalls = [r["char_recall"] for r in rows]
    summary = {
        "dataset": "CASIA-HWDB2-line (Teklia/HF)",
        "engine": "rapidocr-local",
        "lines": len(rows),
        "char_recall_avg": round(sum(recalls) / len(recalls), 4),
        "char_recall_p50": round(sorted(recalls)[len(recalls) // 2], 4),
        "exact_match": round(sum(1 for r in rows if r["char_recall"] == 1.0) / len(rows), 4),
    }
    (OUT_DIR / "handwriting_text.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
