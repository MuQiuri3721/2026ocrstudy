"""PaddleOCR（PP-OCRv5）适配器：解析、引擎调用与降级链的单测。

真实模型体积较大，CI 不安装 paddlepaddle/paddleocr；
这里用假结果对象与假引擎覆盖 3.x / 2.x 两种返回结构。
"""
from __future__ import annotations

import sys
from types import SimpleNamespace

import numpy as np
import pytest

from app.pipelines import ocr_adapter
from app.pipelines.ocr_adapter import (
    HttpAdapter,
    MockDemoAdapter,
    PaddleOcrAdapter,
    RapidOcrAdapter,
    build_configured_adapter,
    parse_paddleocr_result,
)


def test_parse_paddleocr_v3_polygons():
    raw = [
        {
            "res": {
                "rec_texts": ["第一题 求导", "第二题 求极限"],
                "rec_scores": [0.98, 0.55],
                "rec_polys": [
                    [[10, 20], [110, 20], [110, 40], [10, 40]],
                    [[10, 60], [210, 60], [210, 90], [10, 90]],
                ],
            }
        }
    ]

    result = parse_paddleocr_result(raw, page_no=2)

    assert result.provider == "paddleocr"
    assert [block.text for block in result.blocks] == ["第一题 求导", "第二题 求极限"]
    assert result.blocks[0].bbox == (10.0, 20.0, 110.0, 40.0)
    assert result.blocks[1].confidence == 0.55
    assert all(block.page_no == 2 for block in result.blocks)


def test_parse_paddleocr_v3_result_object_and_boxes():
    raw = [
        SimpleNamespace(
            json={
                "res": {
                    "rec_texts": ["选择题"],
                    "rec_scores": np.array([0.91]),
                    "rec_boxes": np.array([[1, 2, 31, 42]]),
                }
            }
        )
    ]

    result = parse_paddleocr_result(raw)

    assert len(result.blocks) == 1
    assert result.blocks[0].bbox == (1.0, 2.0, 31.0, 42.0)
    assert result.blocks[0].confidence == 0.91


def test_parse_paddleocr_v2_nested_list():
    box = [[10, 10], [100, 10], [100, 30], [10, 30]]
    raw = [[[box, ("旧版文本", 0.77)]]]

    result = parse_paddleocr_result(raw)

    assert [block.text for block in result.blocks] == ["旧版文本"]
    assert result.blocks[0].bbox == (10.0, 10.0, 100.0, 30.0)
    assert result.blocks[0].confidence == 0.77


def test_parse_paddleocr_ignores_empty_and_unknown_payload():
    assert parse_paddleocr_result(None).blocks == []
    assert parse_paddleocr_result([{"res": {"rec_texts": ["", "  "], "rec_scores": [0.9, 0.9]}}]).blocks == []
    assert parse_paddleocr_result({"foo": "bar"}).blocks == []


def test_paddle_adapter_calls_predict_with_input_keyword():
    class FakeEngine:
        def __init__(self) -> None:
            self.image = None

        def predict(self, **kwargs):
            self.image = kwargs.get("input")
            return [{"res": {"rec_texts": ["识别成功"], "rec_scores": [0.95],
                             "rec_polys": [[[0, 0], [9, 0], [9, 9], [0, 9]]]}}]

    engine = FakeEngine()
    adapter = PaddleOcrAdapter(lambda: engine)
    image = np.zeros((12, 12, 3), dtype=np.uint8)
    image[:, :, 0] = 10  # 蓝色通道非零，便于验证通道转换

    result = adapter.parse_image(image, page_no=3)

    # PP-OCRv5 的 predict 期望 RGB，适配器必须把 BGR 输入转过去
    assert engine.image is not image
    assert engine.image[:, :, 0].max() == 0
    assert engine.image[:, :, 2].max() == 10
    assert result.blocks[0].text == "识别成功"
    assert result.blocks[0].page_no == 3


def test_paddle_adapter_supports_legacy_ocr_engine():
    class LegacyEngine:
        def ocr(self, image, cls=True):
            return [[[[0, 0], [9, 0], [9, 9], [0, 9]], ("旧接口", 0.8)]]

    adapter = PaddleOcrAdapter(lambda: LegacyEngine())
    result = adapter.parse_image(np.zeros((8, 8, 3), dtype=np.uint8))

    assert result.provider == "paddleocr"
    assert result.blocks[0].text == "旧接口"


def test_paddle_adapter_handles_missing_and_corrupt_files(tmp_path):
    adapter = PaddleOcrAdapter(lambda: None)
    assert adapter.parse(str(tmp_path / "missing.png")).blocks == []

    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not-an-image")
    result = adapter.parse(str(broken))
    assert result.provider == "paddleocr"
    assert result.blocks == []


def test_get_paddle_engine_falls_back_for_v2_signature(monkeypatch):
    class FakePaddleOCR:
        def __init__(self, **kwargs) -> None:
            unsupported = {"device", "ocr_version", "use_doc_orientation_classify",
                           "use_doc_unwarping", "use_textline_orientation"}
            if unsupported & set(kwargs):
                raise TypeError("unexpected keyword argument")
            self.kwargs = kwargs

    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(PaddleOCR=FakePaddleOCR))
    monkeypatch.setattr(ocr_adapter, "_PADDLE_OCR_ENGINE", None)
    monkeypatch.setattr(ocr_adapter, "_PADDLE_OCR_KEY", ("", "", ""))

    engine = ocr_adapter._get_paddleocr_engine("ch", "cpu", "PP-OCRv5")

    assert isinstance(engine, FakePaddleOCR)
    assert engine.kwargs == {"lang": "ch"}


def test_build_configured_adapter_prefers_paddleocr(monkeypatch):
    monkeypatch.setattr(ocr_adapter, "is_paddleocr_available", lambda: True)
    monkeypatch.setattr(ocr_adapter, "is_rapidocr_available", lambda: True)

    explicit = build_configured_adapter("paddleocr")
    automatic = build_configured_adapter("auto")

    assert isinstance(explicit, PaddleOcrAdapter)
    assert isinstance(automatic, PaddleOcrAdapter)


def test_auto_skips_unreachable_umi_ocr_and_uses_local_engine(monkeypatch):
    """auto 降级链必须探测可达性：配了 URL 但服务不可达时回退本地引擎。

    回归场景：根 .env 的 UMI_OCR_BASE_URL 指向 Docker 内的 umi-ocr 主机名，
    本机直跑时 DNS 解析失败；旧实现照配置直接选中该 provider，整单解析直接 FAILED。
    """
    monkeypatch.setattr(ocr_adapter, "_umi_ocr_reachable", lambda *a, **k: False)
    adapter = build_configured_adapter("auto", umi_base_url="http://umi-ocr:1224")
    assert not isinstance(adapter, HttpAdapter)
    assert isinstance(adapter, (PaddleOcrAdapter, RapidOcrAdapter, MockDemoAdapter))


def test_auto_uses_umi_ocr_when_reachable(monkeypatch):
    monkeypatch.setattr(ocr_adapter, "_umi_ocr_reachable", lambda *a, **k: True)
    adapter = build_configured_adapter("auto", umi_base_url="http://127.0.0.1:1224")
    assert isinstance(adapter, HttpAdapter)
    assert adapter.name == "umi_ocr"


def test_http_adapter_falls_back_to_local_when_remote_fails():
    """auto 模式下远程识别失败要回退本地引擎，而不是让整单解析抛错。"""

    def _fail(_path: str) -> dict:
        raise RuntimeError("connection refused")

    adapter = HttpAdapter("umi_ocr", _fail, fallback=MockDemoAdapter())
    result = adapter.parse("whatever.png")
    assert result.provider == "mock_demo"
    assert len(result.blocks) == 3


def test_explicit_umi_ocr_has_no_fallback():
    """显式指定 provider 时尊重用户意图，不静默换引擎。"""

    def _fail(_path: str) -> dict:
        raise RuntimeError("connection refused")

    adapter = HttpAdapter("umi_ocr", _fail)
    with pytest.raises(RuntimeError):
        adapter.parse("whatever.png")


def test_build_configured_adapter_falls_back_to_rapid_then_reports_missing_engine(monkeypatch):
    monkeypatch.setattr(ocr_adapter, "is_paddleocr_available", lambda: False)
    monkeypatch.setattr(ocr_adapter, "is_rapidocr_available", lambda: True)
    assert isinstance(build_configured_adapter("paddleocr"), RapidOcrAdapter)

    monkeypatch.setattr(ocr_adapter, "is_rapidocr_available", lambda: False)
    with pytest.raises(RuntimeError, match="OCR"):
        build_configured_adapter("paddleocr")
    assert isinstance(build_configured_adapter("mock_demo"), MockDemoAdapter)


def test_health_ready_reports_ocr_availability():
    from fastapi.testclient import TestClient

    from app.main import app

    payload = TestClient(app).get("/health/ready").json()

    assert payload["ready"] is True
    assert payload["ocrProvider"]
    assert set(payload["ocrAvailable"]) == {"paddleocr", "rapidocr", "baidu", "umiOcr"}
    assert all(isinstance(value, bool) for value in payload["ocrAvailable"].values())


def test_limit_long_side_caps_and_returns_scale():
    image = np.zeros((4800, 2400, 3), dtype=np.uint8)
    out, scale = ocr_adapter.limit_long_side(image)
    assert max(out.shape[:2]) == ocr_adapter.OCR_MAX_SIDE
    assert abs(scale - ocr_adapter.OCR_MAX_SIDE / 4800) < 1e-6


def test_limit_long_side_noop_when_within_limit():
    image = np.zeros((800, 600, 3), dtype=np.uint8)
    out, scale = ocr_adapter.limit_long_side(image, 2000)
    assert out is image
    assert scale == 1.0


def test_rapidocr_parse_image_restores_bbox_coordinates():
    seen: dict = {}

    def fake_engine(image):
        seen["shape"] = image.shape
        return ([[[[10, 20], [110, 20], [110, 60], [10, 60]], "1. 求极限", 0.9]], None)

    adapter = RapidOcrAdapter(engine_factory=lambda: fake_engine)
    page = np.zeros((4800, 2400, 3), dtype=np.uint8)
    result = adapter.parse_image(page)
    assert max(seen["shape"][:2]) == ocr_adapter.OCR_MAX_SIDE
    assert result.blocks
    assert result.blocks[0].bbox == (20.0, 40.0, 220.0, 120.0)
