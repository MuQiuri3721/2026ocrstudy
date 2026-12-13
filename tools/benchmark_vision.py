"""视觉链路基准评测：用 manifest 里的 GT（题号/位置/红笔标记/版面）跑一遍真实流水线。

用法：
  python tools/benchmark_vision.py --mode fast
输出：
  data/benchmark/results.json
  docs/BENCHMARK_BASELINE.md
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = PROJECT_ROOT / "ai-service"
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples" / "papers"
OUT_JSON = PROJECT_ROOT / "data" / "benchmark" / "results.json"
OUT_MD = PROJECT_ROOT / "docs" / "BENCHMARK_BASELINE.md"

sys.path.insert(0, str(SERVICE_DIR))
os.environ.setdefault("INLINE_EXEC_MODE", "true")
os.environ.setdefault("OCR_PROVIDER", "rapidocr")
os.environ.setdefault("MINERU_ENABLED", "0")


def iou(a: list[float], b: list[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _norm_box(box: list[float], size: tuple[float, float]) -> list[float]:
    w, h = size
    if w <= 0 or h <= 0:
        return box
    if max(box) > 1.5:
        return [box[0] / w, box[1] / h, box[2] / w, box[3] / h]
    return box


def match_questions(gt: list[dict], pred: list[dict], page_size: tuple[float, float] = (0, 0)) -> list[tuple[dict, dict, float]]:
    """贪心匹配：优先按 IoU，其次按顺序。"""
    pairs: list[tuple[dict, dict, float]] = []
    used_pred: set[int] = set()
    for index, gt_q in enumerate(gt):
        best_iou, best_j = 0.0, -1
        gt_box = gt_q.get("bbox_n")
        if gt_box:
            for j, pred_q in enumerate(pred):
                if j in used_pred:
                    continue
                pred_box = pred_q.get("bbox_n") or pred_q.get("bbox")
                if not pred_box:
                    continue
                pred_box = _norm_box(list(pred_box), page_size)
                score = iou(gt_box, pred_box)
                if score > best_iou:
                    best_iou, best_j = score, j
        if best_j == -1:
            for j in range(len(pred)):
                if j not in used_pred:
                    best_j, best_iou = j, 0.0
                    break
        if best_j == -1:
            continue
        used_pred.add(best_j)
        pairs.append((gt_q, pred[best_j], best_iou))
    return pairs


def _norm(text: str) -> str:
    return "".join(ch for ch in (text or "") if not ch.isspace())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", default="fast", choices=["fast", "precise"])
    parser.add_argument("--manifest", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--tag", default="")
    args = parser.parse_args()

    from app.pipelines.orchestrator import get_default_pipeline  # noqa: PLC0415

    manifest_path = Path(args.manifest) if args.manifest else (SAMPLES_DIR / "manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pipeline = get_default_pipeline()

    rows: list[dict] = []
    latencies: list[float] = []
    tp = fp = fn = 0
    mark_hit = mark_total = 0
    layout_hit = layout_total = 0
    char_sim: list[float] = []
    answer_recall: list[float] = []

    for sample in manifest["samples"]:
        path = SAMPLES_DIR / sample["file"]
        if not path.exists():
            continue
        page_gt = sample["pages"][0]
        started = time.time()
        try:
            out = pipeline.run(
                {
                    "filePath": str(path),
                    "subject": "math_high",
                    "parseMode": args.mode,
                    "pageRange": "1",
                }
            )
            result = out.get("result", out)
            error = None
        except Exception as exc:  # noqa: BLE001
            result, error = {"questions": [], "layoutMode": ""}, f"{type(exc).__name__}: {exc}"
        latency = time.time() - started
        latencies.append(latency)

        gt_questions = page_gt.get("questions", [])
        pred_questions = result.get("questions", [])
        page_size = (float(result.get("pages", [{}])[0].get("rawWidth", 0) or 0), float(result.get("pages", [{}])[0].get("rawHeight", 0) or 0))
        pairs = match_questions(gt_questions, pred_questions, page_size)

        tp += len(pairs)
        fn += len(gt_questions) - len(pairs)
        fp += len(pred_questions) - len(pairs)

        pages = result.get("pages") or [{}]
        detected_layout = result.get("layoutMode") or result.get("layout") or pages[0].get("layout") or ""
        layout_ok = None
        if page_gt.get("layout"):
            layout_total += 1
            layout_ok = detected_layout == page_gt["layout"]
            layout_hit += 1 if layout_ok else 0

        marks_ok = None
        if page_gt.get("evaluate_marks"):
            hit = total = 0
            for gt_q, pred_q, _ in pairs:
                if gt_q.get("mark") in (None, ""):
                    continue
                total += 1
                pred_mark = (pred_q.get("markType") or pred_q.get("mark") or "none").lower()
                hit += 1 if pred_mark == str(gt_q.get("mark")).lower() else 0
            mark_hit += hit
            mark_total += total
            marks_ok = [hit, total]

        gt_text = _norm(" ".join(line["text"] for line in page_gt.get("lines", [])))
        pred_text = _norm(" ".join(q.get("stem", "") for q in pred_questions))
        similarity = 0.0
        if gt_text:
            common = sum(1 for ch in gt_text if ch in pred_text)
            similarity = common / len(gt_text)
        char_sim.append(similarity)

        answer_sims = []
        for gt_q, pred_q, _iou in pairs:
            gt_answer = _norm(gt_q.get("studentAnswer") or "")
            if not gt_answer:
                continue
            pred_answer = _norm(pred_q.get("answerText") or "")
            answer_sims.append(sum(1 for ch in gt_answer if ch in pred_answer) / len(gt_answer))
        if answer_sims:
            answer_recall.append(sum(answer_sims) / len(answer_sims))

        rows.append(
            {
                "id": sample["id"],
                "file": sample["file"],
                "mode": args.mode,
                "error": error,
                "gt_questions": len(gt_questions),
                "pred_questions": len(pred_questions),
                "matched": len(pairs),
                "avg_iou": round(statistics.mean([p[2] for p in pairs]), 4) if pairs else 0.0,
                "layout_gt": page_gt.get("layout"),
                "layout_pred": detected_layout,
                "layout_ok": layout_ok,
                "marks": marks_ok,
                "marks_pred": [(q.get("markType") or q.get("mark") or "none") for q in pred_questions],
                "marks_gt": [q.get("mark") for q in gt_questions],
                "char_recall": round(similarity, 4),
                "answer_recall": round(sum(answer_sims) / len(answer_sims), 4) if answer_sims else 0.0,
                "latency_s": round(latency, 2),
                "image": str(path.resolve()),
                "gt_boxes": [list(q.get("bbox_n") or []) for q in gt_questions],
                "pred_boxes": [
                    [
                        round(min(q["bbox"][0], q["bbox"][2]) / (page_size[0] or 1), 4),
                        round(min(q["bbox"][1], q["bbox"][3]) / (page_size[1] or 1), 4),
                        round(max(q["bbox"][0], q["bbox"][2]) / (page_size[0] or 1), 4),
                        round(max(q["bbox"][1], q["bbox"][3]) / (page_size[1] or 1), 4),
                    ]
                    for q in pred_questions
                    if q.get("bbox") and q.get("bboxCoord") == "processed"
                ],
            }
        )
        print(f"{sample['id']}: gt={len(gt_questions)} pred={len(pred_questions)} "
              f"match={len(pairs)} iou={rows[-1]['avg_iou']} mark={marks_ok} {latency:.1f}s")

    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    p95 = statistics.quantiles(latencies, n=20)[-1] if len(latencies) >= 2 else (latencies[0] if latencies else 0.0)

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": args.mode,
        "pages": len(rows),
        "question_f1": round(f1, 4),
        "question_precision": round(precision, 4),
        "question_recall": round(recall, 4),
        "layout_accuracy": round(layout_hit / layout_total, 4) if layout_total else None,
        "mark_accuracy": round(mark_hit / mark_total, 4) if mark_total else None,
        "mark_pairs": [mark_hit, mark_total],
        "char_recall_avg": round(statistics.mean(char_sim), 4) if char_sim else 0.0,
        "answer_recall_avg": round(statistics.mean(answer_recall), 4) if answer_recall else 0.0,
        "latency_p50_s": round(statistics.median(latencies), 2) if latencies else 0.0,
        "latency_p95_s": round(p95, 2),
        "rows": rows,
    }

    out_json = Path(args.out) if args.out else OUT_JSON
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 视觉链路基准基线",
        "",
        f"- 生成时间：{summary['generated_at']}",
        f"- 解析档位：{summary['mode']}",
        f"- 页数：{summary['pages']}",
        "",
        "| 指标 | 数值 | 说明 |",
        "|---|---|---|",
        f"| 题号切分 F1 | {summary['question_f1']:.2%} | TP={tp} FP={fp} FN={fn} |",
        f"| 题号切分 精确率 | {summary['question_precision']:.2%} | 检出题目中正确的比例 |",
        f"| 题号切分 召回率 | {summary['question_recall']:.2%} | GT 题目被检出的比例 |",
        f"| 版面判定准确率 | {summary['layout_accuracy']:.2%} | 单栏/双栏 |" if summary["layout_accuracy"] is not None else "| 版面判定准确率 | — | 无 GT |",
        f"| 红笔标记准确率 | {summary['mark_accuracy']:.2%} | 标注红笔的页共 {mark_total} 题 |" if summary["mark_accuracy"] is not None else "| 红笔标记准确率 | — | 无 GT |",
        f"| 题干字符召回 | {summary['char_recall_avg']:.2%} | GT 字符在结果中出现的比例 |",
        f"| 延迟 P50 / P95 | {summary['latency_p50_s']}s / {summary['latency_p95_s']}s | 单页端到端 |",
        "",
        "## 逐页明细",
        "",
        "| 页 | GT题数 | 检出 | 匹配 | 平均IoU | 版面 | 红笔 | 用时 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        marks = f"{row['marks'][0]}/{row['marks'][1]}" if row["marks"] else "—"
        lines.append(
            f"| {row['id']} | {row['gt_questions']} | {row['pred_questions']} | {row['matched']} | "
            f"{row['avg_iou']} | {'✓' if row['layout_ok'] else ('—' if row['layout_ok'] is None else '✗')} | "
            f"{marks} | {row['latency_s']}s |"
        )
    lines += ["", "> 该基线用于对照后续改动，不作为对外效果承诺。"]
    if not args.tag:
        OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
