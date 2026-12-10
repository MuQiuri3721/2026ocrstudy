import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ai-service" / "scripts"))

import eval_multipage_pdf  # noqa: E402


def test_generate_and_evaluate_multipage_pdfs(tmp_path):
    manifest = eval_multipage_pdf.generate_pdfs(tmp_path)
    assert len(manifest["documents"]) == 3
    assert [document["expectedPages"] for document in manifest["documents"]] == [2, 3, 4]
    assert len(list(tmp_path.glob("*.pdf"))) == 3

    metrics = eval_multipage_pdf.evaluate(tmp_path, report_path=None)

    assert metrics["documents"] == 3
    assert metrics["pages"] == 9
    assert metrics["page_count_accuracy"] == 1.0
    assert metrics["page_range_accuracy"] == 1.0
    assert metrics["layout_accuracy"] == 1.0
    assert metrics["mark_accuracy"] >= 0.95
    assert metrics["avg_page_ms"] > 0
    assert metrics["accepted"] is True


def test_repository_pdf_sample_pack_is_present():
    samples_dir = eval_multipage_pdf.DEFAULT_OUT
    manifest = json.loads((samples_dir / "manifest.json").read_text(encoding="utf-8"))

    assert len(manifest["documents"]) == 3
    for document in manifest["documents"]:
        assert (samples_dir / document["file"]).exists()
        assert document["expectedPages"] >= 2
