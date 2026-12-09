import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-service" / "scripts"))

import run_eval  # noqa: E402


def test_evaluate_returns_valid_metrics():
    result = run_eval.evaluate()
    metrics = result["metrics"]

    assert metrics["samples"] == 60
    assert metrics["text_samples"] + metrics["layout_samples"] + metrics["mark_samples"] == 60
    assert 0.0 <= metrics["kp_top3"] <= 1.0
    assert 0.0 <= metrics["kp_top5"] <= 1.0
    assert metrics["kp_top5"] >= metrics["kp_top3"]
    assert metrics["split_coverage"] == 1.0
    assert metrics["mark_accuracy"] >= 0.9
    assert metrics["citation_violation_guarded"] == 0.0
    assert metrics["citation_violation_baseline"] > 0.0
    assert metrics["latency_p95_ms"] > 0.0
    assert set(result["ablation"]) == {"baseline", "guarded"}


def test_report_file_is_generated():
    report = ROOT / "docs" / "EVAL_REPORT.md"
    assert report.exists()
    content = report.read_text(encoding="utf-8")
    assert "# 知阅启思 评测报告" in content
    assert "双校验消融" in content
    assert "100.00%" in content or "97.73%" in content
    assert json.loads((ROOT / "docs" / "eval_metrics.json").read_text(encoding="utf-8"))["metrics"]["samples"] == 60
