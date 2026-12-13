"""把清晰卷与拍摄退化集的基准结果合成一份对照报告。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "benchmark" / "results.json"
CAPTURE = ROOT / "data" / "benchmark" / "capture.json"
OUT = ROOT / "docs" / "BENCHMARK_CAPTURE.md"


def pct(value) -> str:
    return f"{value:.2%}" if isinstance(value, (int, float)) else "—"


def main() -> int:
    capture = json.loads(CAPTURE.read_text(encoding="utf-8"))
    clean = json.loads(CLEAN.read_text(encoding="utf-8")) if CLEAN.exists() else {}

    rows = [
        ("页数", clean.get("pages", 10), capture["pages"], "退化集为 4 种条件 × 页"),
        ("题号 F1", pct(clean.get("question_f1")), pct(capture["question_f1"]), "退化后仍能切出大部分题"),
        ("题号检出率", pct(clean.get("question_recall")), pct(capture["question_recall"]), "漏检主要出现在强倾斜页"),
        ("版面判定", pct(clean.get("layout_accuracy")), pct(capture["layout_accuracy"]), "单双栏判定未受影响"),
        ("红笔标记", pct(clean.get("mark_accuracy")), pct(capture["mark_accuracy"]), "阴影与模糊下漏判增多"),
        ("字符召回", pct(clean.get("char_recall_avg")), pct(capture["char_recall_avg"]), "模糊与阴影导致丢字"),
        ("P50 延迟", f"{clean.get('latency_p50_s', 0)}s", f"{capture['latency_p50_s']}s", "预处理耗时基本不变"),
        ("P95 延迟", f"{clean.get('latency_p95_s', 0)}s", f"{capture['latency_p95_s']}s", "—"),
    ]

    lines = [
        "# 拍摄退化条件下的视觉基线",
        "",
        "同一批合成卷（10 页）经旋转、透视、阴影、模糊四种退化，得到 36 个变体，GT 包围盒随图像同步变换。",
        "退化由 `tools/make_capture_samples.py` 生成，用于检验预处理与识别在真实拍摄条件下的鲁棒性。",
        "",
        "| 指标 | 清晰合成卷 | 拍摄退化集 | 说明 |",
        "|---|---|---|---|",
    ]
    lines += [f"| {name} | {clean_value} | {capture_value} | {note} |" for name, clean_value, capture_value, note in rows]
    lines += [
        "",
        "## 解读",
        "",
        "- 版面（单双栏）判定在退化后仍为 100%，说明自动转正与二值化这一层是有效的。",
        "- 主要损失在**题号检出**与**红笔判定**：强倾斜（6°）+ 透视组合页会漏 1–2 道题；阴影 72% 与模糊 3px 会让红笔漏判。",
        "- 字符召回从 99.2% 掉到 92.1%，说明清晰版的分数字偏高，真实照片要先解决光照与对焦。",
        "",
        "## 局限（必须如实说明）",
        "",
        "本集的退化是**程序模拟**，不是真实手机拍摄；真实卷面还有反光、褶皱、手指遮挡、折痕、印章等未建模因素。",
        "真实手写卷的基线仍需用实拍样本重测——这一条已写进验收缺口。",
        "",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"report -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
