import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-service" / "scripts"))

import generate_sample_papers  # noqa: E402
import run_vision_batch_eval  # noqa: E402


def test_generate_pack_and_batch_eval(tmp_path):
    manifest = generate_sample_papers.generate(tmp_path)

    assert len(manifest["samples"]) == 10
    assert (tmp_path / "manifest.json").exists()
    assert len(list(tmp_path.glob("*.png"))) == 9
    assert len(list(tmp_path.glob("*.pdf"))) == 1

    metrics = run_vision_batch_eval.evaluate(tmp_path, report_path=None)

    assert metrics["samples"] == 10
    assert metrics["pages"] == 12
    assert metrics["layout_accuracy"] == 1.0
    assert metrics["bw_degrade_rate"] == 1.0
    assert metrics["mark_accuracy"] >= 0.95
    assert metrics["header_pixel_coverage"] == 1.0
    assert metrics["perspective_stability"] == 1.0
    assert metrics["illumination_stability"] == 1.0
    assert metrics["avg_page_ms"] > 0
    assert metrics["accepted"] is True


def test_repository_sample_pack_is_present():
    samples_dir = run_vision_batch_eval.DEFAULT_SAMPLES
    manifest = json.loads((samples_dir / "manifest.json").read_text(encoding="utf-8"))

    assert len(manifest["samples"]) == 10
    for sample in manifest["samples"]:
        assert (samples_dir / sample["file"]).exists()
        assert sample["pages"]
