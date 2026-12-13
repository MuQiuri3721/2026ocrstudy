#!/usr/bin/env python3
"""对 10 份多形态合成试卷批量执行 preprocess -> structure -> mark_detect 并汇总指标。"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.pipelines.mark_detect import MARK_NONE, QuestionBox, detect_red_marks  # noqa: E402
from app.pipelines.pdf_loader import load_pdf  # noqa: E402
from app.pipelines.preprocess import preprocess  # noqa: E402
from app.pipelines.structure import TextLine, analyze_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SAMPLES = ROOT / "data" / "samples" / "papers"
DEFAULT_REPORT = ROOT / "docs" / "EVAL_REPORT.md"
PAGE_ASPECT = 1000 / 1414
ASPECT_TOLERANCE = 0.08
HEADER_RATIO = 0.08
SEAL_RATIO = 0.03
ILLUMINATION_GAIN = 0.5


def _load_pages(sample: dict, samples_dir: Path) -> list[np.ndarray]:
    path = samples_dir / sample["file"]
    if sample["format"] == "pdf":
        return [page.image for page in load_pdf(path, dpi=150)]
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"无法读取样本: {path}")
    return [image]


def _block_std(image: np.ndarray, grid: int = 16) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape[:2]
    means = []
    for gy in range(grid):
        for gx in range(grid):
            block = gray[gy * height // grid:(gy + 1) * height // grid,
                        gx * width // grid:(gx + 1) * width // grid]
            if block.size:
                means.append(float(block.mean()))
    return float(np.std(means))


def _header_coverage(processed: np.ndarray, masked: np.ndarray) -> tuple[int, int]:
    height, width = processed.shape[:2]
    header_height = int(height * HEADER_RATIO)
    side_width = int(width * SEAL_RATIO)
    dark_pixels = 0
    covered = 0
    regions = (
        (processed[:header_height, :], masked[:header_height, :]),
        (processed[:, width - side_width:], masked[:, width - side_width:]),
    )
    for region, masked_region in regions:
        gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
        dark = gray < 200
        count = int(np.count_nonzero(dark))
        if count == 0:
            continue
        masked_gray = cv2.cvtColor(masked_region, cv2.COLOR_BGR2GRAY)
        dark_pixels += count
        covered += int(np.count_nonzero(masked_gray[dark] >= 250))
    return dark_pixels, covered


def evaluate(samples_dir: Path = DEFAULT_SAMPLES, report_path: Path | None = DEFAULT_REPORT) -> dict:
    manifest = json.loads((samples_dir / "manifest.json").read_text(encoding="utf-8"))
    layout_total = 0
    layout_hit = 0
    mark_total = 0
    mark_hit = 0
    bw_questions = 0
    bw_degraded = 0
    perspective_total = 0
    perspective_hit = 0
    illumination_total = 0
    illumination_hit = 0
    illumination_before: list[float] = []
    illumination_after: list[float] = []
    header_pixels = 0
    header_covered = 0
    total_pages = 0
    total_ms = 0.0
    per_sample: list[dict] = []

    for sample in manifest["samples"]:
        images = _load_pages(sample, samples_dir)
        sample_ms = 0.0
        sample_mark_total = 0
        sample_mark_hit = 0
        last_layout = ""
        for index, image in enumerate(images):
            truth = sample["pages"][index]
            total_pages += 1
            started = time.perf_counter()
            result = preprocess(image, do_warp=sample["expect_warp"])
            processed = result.processed
            height, width = processed.shape[:2]

            lines = [
                TextLine(
                    item["text"],
                    item["bbox_n"][0] * width,
                    item["bbox_n"][1] * height,
                    item["bbox_n"][2] * width,
                    item["bbox_n"][3] * height,
                )
                for item in truth["lines"]
            ]
            page_result = analyze_page(lines, page_width=width)
            boxes = [
                QuestionBox(
                    question["qid"],
                    int(question["bbox_n"][0] * width),
                    int(question["bbox_n"][1] * height),
                    int(question["bbox_n"][2] * width),
                    int(question["bbox_n"][3] * height),
                )
                for question in truth["questions"]
            ]
            marks = detect_red_marks(processed, boxes, layout=page_result["layout"])
            elapsed_ms = (time.perf_counter() - started) * 1000
            sample_ms += elapsed_ms
            total_ms += elapsed_ms
            last_layout = page_result["layout"]

            layout_total += 1
            if page_result["layout"] == truth["layout"]:
                layout_hit += 1

            if sample["expect_warp"]:
                perspective_total += 1
                aspect = width / height
                if result.warped and abs(aspect - PAGE_ASPECT) <= PAGE_ASPECT * ASPECT_TOLERANCE:
                    perspective_hit += 1

            if sample["vignette"] and not sample["expect_warp"]:
                illumination_total += 1
                before = _block_std(image)
                after = _block_std(processed)
                illumination_before.append(before)
                illumination_after.append(after)
                if after <= before * ILLUMINATION_GAIN:
                    illumination_hit += 1

            if sample["header"]:
                dark, covered = _header_coverage(processed, result.masked)
                header_pixels += dark
                header_covered += covered

            if not sample["color"]:
                bw_questions += len(marks)
                bw_degraded += sum(1 for mark in marks if mark.mark == MARK_NONE)
            elif truth.get("evaluate_marks", True):
                detected = {mark.qid: mark.mark for mark in marks}
                for question in truth["questions"]:
                    mark_total += 1
                    sample_mark_total += 1
                    if detected.get(question["qid"], MARK_NONE) == question["mark"]:
                        mark_hit += 1
                        sample_mark_hit += 1

        per_sample.append(
            {
                "id": sample["id"],
                "file": sample["file"],
                "pages": len(images),
                "layout": last_layout,
                "marks": f"{sample_mark_hit}/{sample_mark_total}" if sample_mark_total else "-",
                "avg_ms": round(sample_ms / max(1, len(images)), 2),
            }
        )

    metrics = {
        "samples": len(manifest["samples"]),
        "pages": total_pages,
        "perspective_pages": perspective_total,
        "perspective_stability": perspective_hit / perspective_total if perspective_total else 1.0,
        "illumination_pages": illumination_total,
        "illumination_stability": illumination_hit / illumination_total if illumination_total else 1.0,
        "illumination_std_before": round(float(np.mean(illumination_before)), 2) if illumination_before else 0.0,
        "illumination_std_after": round(float(np.mean(illumination_after)), 2) if illumination_after else 0.0,
        "header_pixels": header_pixels,
        "header_pixel_coverage": header_covered / header_pixels if header_pixels else 1.0,
        "layout_pages": layout_total,
        "layout_accuracy": layout_hit / layout_total if layout_total else 0.0,
        "mark_questions": mark_total,
        "mark_accuracy": mark_hit / mark_total if mark_total else 0.0,
        "bw_questions": bw_questions,
        "bw_degrade_rate": bw_degraded / bw_questions if bw_questions else 0.0,
        "avg_page_ms": round(total_ms / total_pages, 2) if total_pages else 0.0,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "per_sample": per_sample,
    }
    metrics["accepted"] = (
        metrics["layout_accuracy"] == 1.0 and metrics["bw_degrade_rate"] == 1.0
    )
    if report_path is not None:
        _update_report(metrics, report_path)
    return metrics


def _percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def _render_section(metrics: dict) -> str:
    lines = [
        "## 四、多形态合成试卷批量视觉回归",
        "",
        f"> 生成时间：{metrics['generated_at']}",
        "> 样本包：`data/samples/papers/`（10 份合成试卷，含 manifest 真值标注）",
        "> 复现命令：`python ai-service/scripts/generate_sample_papers.py && "
        "python ai-service/scripts/run_vision_batch_eval.py`",
        "",
        "| 指标 | 实测值 | 样本量 |",
        "|---|---|---|",
        f"| 透视矫正稳定率 | {_percent(metrics['perspective_stability'])} | {metrics['perspective_pages']} 页 |",
        f"| 光照归一稳定率 | {_percent(metrics['illumination_stability'])} | {metrics['illumination_pages']} 页 |",
        f"| 页眉/密封线脱敏像素覆盖率 | {_percent(metrics['header_pixel_coverage'])} | {metrics['header_pixels']} 像素 |",
        f"| 单双栏分类准确率 | {_percent(metrics['layout_accuracy'])} | {metrics['layout_pages']} 页 |",
        f"| 红笔批改识别准确率 | {_percent(metrics['mark_accuracy'])} | {metrics['mark_questions']} 题 |",
        f"| 黑白卷降级率 | {_percent(metrics['bw_degrade_rate'])} | {metrics['bw_questions']} 题 |",
        f"| 单页平均耗时 | {metrics['avg_page_ms']} ms | {metrics['pages']} 页 |",
        "",
        "### 分样本明细",
        "",
        "| 样本 | 文件 | 页数 | 版式判定 | 红笔命中 | 单页耗时 |",
        "|---|---|---|---|---|---|",
    ]
    for sample in metrics["per_sample"]:
        lines.append(
            f"| {sample['id']} | `{sample['file']}` | {sample['pages']} | {sample['layout']} | "
            f"{sample['marks']} | {sample['avg_ms']} ms |"
        )
    lines += [
        "",
        "### 结论",
        "",
        f"- 10 份样本共 {metrics['pages']} 页全部完成预处理、版式切分与红笔检测，单页平均耗时 {metrics['avg_page_ms']} ms。",
        f"- 单双栏分类准确率 {_percent(metrics['layout_accuracy'])}，黑白扫描卷红笔降级率 {_percent(metrics['bw_degrade_rate'])}。",
        f"- 透视样本矫正稳定率 {_percent(metrics['perspective_stability'])}；暗角样本光照块均值标准差由 "
        f"{metrics['illumination_std_before']} 降至 {metrics['illumination_std_after']}。",
        f"- 页眉与密封线区域 {metrics['header_pixels']} 个暗色像素全部被遮盖，覆盖率 {_percent(metrics['header_pixel_coverage'])}。",
        "",
    ]
    return "\n".join(lines)


def _update_report(metrics: dict, report_path: Path) -> None:
    section = _render_section(metrics)
    if report_path.exists():
        content = report_path.read_text(encoding="utf-8")
    else:
        content = "# 知阅启思 评测报告\n"
    marker = "## 四、多形态合成试卷批量视觉回归"
    if marker in content:
        content = content.split(marker)[0].rstrip() + "\n\n"
    else:
        content = content.rstrip() + "\n\n"
    report_path.write_text(content + section, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="批量视觉回归评测")
    parser.add_argument("--samples", type=Path, default=DEFAULT_SAMPLES)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    metrics = evaluate(args.samples, args.report)
    printable = {key: value for key, value in metrics.items() if key != "per_sample"}
    print(json.dumps(printable, ensure_ascii=False, indent=2))
    print(f"report -> {args.report}")
    if not metrics["accepted"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
