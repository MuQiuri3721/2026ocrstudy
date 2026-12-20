"""手写笔记识别护栏与切块的单元测试（不访问外部模型）。"""
import asyncio
import base64

import cv2
import httpx
import numpy as np
import pytest

from app.pipelines import note_vision
from app.pipelines.note_vision import (
    _merge,
    _option_warnings,
    _split_page,
    instability_reason,
    recognize_note,
)


def test_split_page_creates_overlapping_segments():
    page = np.zeros((2000, 800, 3), dtype=np.uint8)
    segments = _split_page(page, 2)
    assert len(segments) == 2
    assert all(seg.shape[1] == 800 for seg in segments)
    # 重叠：第二段顶部应回到第一段底部之前
    assert segments[0].shape[0] + segments[1].shape[0] > 2000


def test_split_page_short_image_not_split():
    page = np.zeros((300, 800, 3), dtype=np.uint8)
    assert len(_split_page(page, 2)) == 1


def test_instability_reason_accepts_normal_text():
    text = "## 多元函数极值\n\n例：求 $z=x^2$ 的极值。\n\n1. 求驻点\n2. 判断 $AC-B^2$"
    assert instability_reason(text) == ""


def test_instability_reason_flags_quad_flood():
    text = "识别结果\n" + "\\quad " * 12
    assert "quad" in instability_reason(text)


def test_instability_reason_flags_repeated_lines():
    text = "\n".join(["$\\quad$ 填充"] * 12)
    assert instability_reason(text) != ""


def test_instability_reason_flags_illegal_command():
    text = "解：$y' + \\frac{1}{x}y = x + 3 + \\frac{2}{x}$ 然后 \\x 乱码填充内容"
    assert "\\x" in instability_reason(text)


def test_instability_reason_flags_too_short():
    assert instability_reason("ok") == "输出过短"


def test_option_warnings_detects_identical_options():
    markdown = "\n".join(
        [
            "3. 干涉条纹间距为（B）。",
            "A. $\\frac{\\lambda d'}{n d}$",
            "B. $\\frac{\\lambda d'}{n d}$",
            "C. $\\frac{\\lambda d'}{n d}$",
            "D. $\\frac{\\lambda d'}{n d}$",
        ]
    )
    assert _option_warnings(markdown)


def test_option_warnings_silent_for_distinct_options():
    markdown = "\n".join(
        [
            "1. 选择（A）。",
            "A. $\\frac{3\\lambda}{2n}$",
            "B. $\\frac{3\\lambda}{n}$",
            "C. $\\frac{3\\lambda}{2}$",
            "D. $3\\lambda$",
        ]
    )
    assert _option_warnings(markdown) == []


def test_merge_drops_overlapping_lines():
    first = "A\nB\nC"
    second = "B\nC\nD"
    assert _merge([first, second]) == "A\nB\nC\nD"


def test_recognize_note_missing_file():
    result = asyncio.run(recognize_note("not-exists.jpg"))
    assert result["markdown"] == ""
    assert result["stats"].get("error")


def test_recognize_note_without_api_key(monkeypatch, tmp_path):
    path = tmp_path / "note_fallback.png"
    cv2.imwrite(str(path), np.full((120, 90, 3), 255, dtype=np.uint8))
    monkeypatch.setattr(note_vision.settings, "vlm_api_key", "")
    monkeypatch.setattr(note_vision.settings, "llm_api_key", "")
    monkeypatch.setattr(note_vision.settings, "data_dir", str(tmp_path), raising=False)

    async def fake_local(pages):
        return "矩阵行列式定义"

    monkeypatch.setattr(note_vision, "_recognize_pages_with_local_ocr", fake_local)
    result = asyncio.run(recognize_note("note_fallback.png"))
    assert result["markdown"] == "矩阵行列式定义"
    assert result["stats"]["model"] == "rapidocr-local"
    assert "VLM_API_KEY" not in " ".join(result["warnings"])


# ---------------- 以下覆盖编码 / 读页 / 路径解析 / 模型调用与重试兜底分支 ----------------


def test_encode_downscales_to_max_side():
    big = np.full((2000, 1200, 3), 210, dtype=np.uint8)
    url = note_vision._encode(big)
    assert url.startswith("data:image/jpeg;base64,")
    raw = base64.b64decode(url.split(",", 1)[1])
    decoded = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert max(decoded.shape[:2]) <= note_vision.MAX_SIDE


def test_read_pages_reads_single_image(tmp_path):
    path = tmp_path / "page.png"
    cv2.imwrite(str(path), np.full((120, 90, 3), 255, dtype=np.uint8))
    pages = note_vision._read_pages(path)
    assert len(pages) == 1
    assert pages[0].shape[1] == 90


def test_read_pages_rejects_broken_file(tmp_path):
    path = tmp_path / "bad.png"
    path.write_bytes(b"not-an-image")
    with pytest.raises(ValueError):
        note_vision._read_pages(path)


def test_resolve_note_path(tmp_path, monkeypatch):
    target = tmp_path / "note.jpg"
    target.write_bytes(b"x")
    monkeypatch.setattr(note_vision.settings, "data_dir", str(tmp_path), raising=False)
    assert note_vision._resolve_note_path("note.jpg") == target.resolve()
    assert note_vision._resolve_note_path(str(target)) == target
    assert note_vision._resolve_note_path("") is None
    assert note_vision._resolve_note_path("missing.jpg") is None


def test_call_model_parses_string_content():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "## 结果"}}]})

    async def run() -> str:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await note_vision._call_model(client, "qwen-plus", "data:image/jpeg;base64,AA", 5)

    assert asyncio.run(run()) == "## 结果"


def test_call_model_handles_list_content_and_empty_choices():
    def list_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": [{"text": "a"}, {"text": "b"}]}}]})

    def empty_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": []})

    async def run(handler) -> str:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await note_vision._call_model(client, "qwen-plus", "data:image/jpeg;base64,AA", 5)

    assert asyncio.run(run(list_handler)) == "ab"
    assert asyncio.run(run(empty_handler)) == ""


STABLE_TEXT = "## 极值判定\n\n求 $z=x^2$ 的驻点，并用二阶偏导判断极大极小，说明判据依据。"


def test_recognize_segment_retries_with_halves(monkeypatch):
    calls: list[str] = []

    async def fake_call(client, model, data_url, timeout):
        calls.append(model)
        if len(calls) == 1:
            return "\\quad " * 12
        return STABLE_TEXT

    monkeypatch.setattr(note_vision, "_call_model", fake_call)
    stats = {"segments": 1, "retries": 0, "fallbacks": 0, "degraded": 0, "reasons": []}
    out = asyncio.run(note_vision._recognize_segment(None, np.zeros((1200, 800, 3), np.uint8), 0, stats, 5))
    assert stats["retries"] == 1
    assert stats["reasons"]
    assert "极值判定" in out


def test_recognize_segment_falls_back_to_other_model(monkeypatch):
    fallback = note_vision.settings.note_vlm_fallback_model

    async def fake_call(client, model, data_url, timeout):
        if model == fallback:
            return STABLE_TEXT
        return "\\quad " * 12

    monkeypatch.setattr(note_vision, "_call_model", fake_call)
    stats = {"segments": 1, "retries": 0, "fallbacks": 0, "degraded": 0, "reasons": []}
    # 高度不足无法再对半切，且 depth 已到 2，只能走换模型兜底
    out = asyncio.run(note_vision._recognize_segment(None, np.zeros((300, 800, 3), np.uint8), 2, stats, 5))
    assert stats["fallbacks"] == 1
    assert "极值判定" in out


def test_recognize_note_happy_path_flags_identical_options(monkeypatch, tmp_path):
    path = tmp_path / "note.png"
    cv2.imwrite(str(path), np.full((900, 700, 3), 250, dtype=np.uint8))
    monkeypatch.setattr(note_vision.settings, "vlm_api_key", "test-key")
    monkeypatch.setattr(note_vision.settings, "data_dir", str(tmp_path), raising=False)
    monkeypatch.setattr(note_vision, "_encode", lambda image: "data:image/jpeg;base64,AA")

    async def fake_call(client, model, data_url, timeout):
        return "## 干涉条纹\n\nA. $\\frac{\\lambda d'}{n d}$\nB. $\\frac{\\lambda d'}{n d}$\nC. $\\frac{\\lambda d'}{n d}$\nD. 其它"

    monkeypatch.setattr(note_vision, "_call_model", fake_call)
    result = asyncio.run(recognize_note("note.png", segments_per_page=1))
    assert result["markdown"]
    assert result["stats"]["segments"] >= 1
    assert result["stats"]["chars"] > 0
    assert any("选项" in item for item in result["warnings"])


def test_merge_drops_half_cut_seam_formula_and_duplicated_heading():
    seg1 = "$$y(x) = \\frac{1}{x}[\\int (x^2+3x+2)dx + C]$$\n2) 二阶常系数齐次线性方程"
    seg2 = "$$\n= \\frac{1}{8}[\\int (x^2+8x+2)dx + C]\n$$\n2) 二阶常系数齐次线性方程\n例：求通解 $y''-3y'+2y=0$"
    merged = _merge([seg1, seg2])
    assert merged.count("2) 二阶常系数齐次线性方程") == 1
    assert "= \\frac{1}{8}" not in merged
    assert "例：求通解" in merged
