"""生成 60 题高中数学评测基准：文本、版式切分、红笔批改与对抗样本。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TAXONOMY = PROJECT_ROOT / "data" / "knowledge" / "math_taxonomy.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "samples" / "eval_benchmark_60.json"


def line(text: str, x1: int, y1: int, x2: int, y2: int) -> dict:
    return {"text": text, "x1": x1, "y1": y1, "x2": x2, "y2": y2}


def build(taxonomy_path: Path) -> list[dict]:
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    candidates = [
        point for point in taxonomy["points"]
        if (point.get("diagnostic_question") or {}).get("question")
    ][:40]

    samples: list[dict] = []
    for index, point in enumerate(candidates, start=1):
        question = point["diagnostic_question"]
        samples.append({
            "id": f"E{index:03d}",
            "type": "text",
            "stem": question["question"],
            "answer": question.get("answer", ""),
            "kp_code": point["code"],
            "adversarial": "none",
        })

    for index in range(8):
        double = index % 2 == 1
        lines = []
        for row in range(3):
            y1 = 100 + row * 200
            y2 = y1 + 60
            left_number = row + 1
            lines.append(line(f"{left_number}. 左栏题目 {left_number}", 50, y1, 450, y2))
            if double:
                right_number = row + 4
                lines.append(line(f"{right_number}. 右栏题目 {right_number}", 550, y1, 950, y2))
        samples.append({
            "id": f"E{41 + index:03d}",
            "type": "layout",
            "layout": "double_column" if double else "single_column",
            "expected_questions": 6 if double else 3,
            "lines": lines,
        })

    marks = ["wrong", "correct", "half", "none"] * 2
    for index, mark in enumerate(marks):
        samples.append({
            "id": f"E{49 + index:03d}",
            "type": "mark",
            "mark": mark,
            "expected": mark,
        })

    adversarial = ["fake_id", "fake_id", "weak_support", "weak_support"]
    for index, mode in enumerate(adversarial):
        base = samples[index]
        samples.append({
            "id": f"E{57 + index:03d}",
            "type": "text",
            "stem": base["stem"],
            "answer": base["answer"],
            "kp_code": base["kp_code"],
            "adversarial": mode,
        })
    return samples


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()

    samples = build(Path(args.taxonomy))
    if len(samples) != 60:
        raise SystemExit(f"样本数量必须为 60，实际 {len(samples)}")
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"BUILT benchmark samples={len(samples)} -> {args.output}")


if __name__ == "__main__":
    main()
