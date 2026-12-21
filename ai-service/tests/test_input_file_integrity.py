from dataclasses import replace
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from app.pipelines.orchestrator import get_default_pipeline
from app.pipelines import ocr_adapter


@pytest.fixture
def real_pipeline(tmp_path):
    return replace(get_default_pipeline(), data_dir=tmp_path, adapter=SimpleNamespace(name="rapidocr"))


def test_missing_upload_is_an_error_in_real_mode(real_pipeline):
    with pytest.raises((FileNotFoundError, ValueError), match="原图|文件"):
        real_pipeline._load_pages("missing.png")


def test_corrupt_image_is_an_error_in_real_mode(real_pipeline, tmp_path):
    (tmp_path / "bad.png").write_bytes(b"not an image")
    with pytest.raises(ValueError, match="原图|解码|图片"):
        real_pipeline._load_pages("bad.png")


def test_corrupt_pdf_does_not_turn_into_a_blank_success(real_pipeline, tmp_path):
    (tmp_path / "bad.pdf").write_bytes(b"not a pdf")
    with pytest.raises(ValueError, match="PDF"):
        real_pipeline._load_pages("bad.pdf")


def test_valid_image_is_loaded_without_placeholder(real_pipeline, tmp_path):
    source = np.zeros((50, 80, 3), dtype=np.uint8)
    (tmp_path / "valid.png").write_bytes(cv2.imencode(".png", source)[1].tobytes())
    pages = real_pipeline._load_pages("valid.png")
    assert pages[0][1].shape == source.shape
    assert not pages[0][1].any()


def test_missing_real_ocr_dependencies_cannot_silently_generate_demo_answers(monkeypatch):
    monkeypatch.setattr(ocr_adapter, "is_paddleocr_available", lambda: False)
    monkeypatch.setattr(ocr_adapter, "is_rapidocr_available", lambda: False)
    with pytest.raises(RuntimeError, match="OCR"):
        ocr_adapter.build_configured_adapter("auto")


def test_misspelled_ocr_provider_is_rejected_instead_of_running_mock():
    with pytest.raises(ValueError, match="provider"):
        ocr_adapter.build_configured_adapter("rapdiocr")
