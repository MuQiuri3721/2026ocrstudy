import cv2
import numpy as np
from PIL import Image, ImageDraw

from app.pipelines.orchestrator import get_default_pipeline


def _write_paper(path):
    image = Image.new("RGB", (800, 1000), "white")
    draw = ImageDraw.Draw(image)
    draw.line((760, 128, 804, 172), fill="red", width=6)
    draw.line((804, 128, 760, 172), fill="red", width=6)
    draw.line([(756, 350), (776, 370), (806, 322)], fill="red", width=6)
    buffer = cv2.imencode(".png", cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR))[1]
    path.write_bytes(buffer.tobytes())


def test_offline_pipeline_returns_callback_result(tmp_path):
    paper = tmp_path / "paper.png"
    _write_paper(paper)

    result = get_default_pipeline().run(
        {"filePath": str(paper), "taskNo": "T-UNIT-RESULT", "parseMode": "fast"}, None
    )
    payload = result["result"]

    assert len(payload["pages"]) == 1
    assert payload["pages"][0]["layout"] == "single_column"
    assert len(payload["questions"]) == 3
    assert [question["markType"] for question in payload["questions"]] == ["wrong", "correct", "none"]
    assert payload["questions"][0]["score"] == 0
    assert payload["questions"][1]["score"] == 6
    # 未批改题目不再伪造 0 分，交由前端显示「未批改」
    assert payload["questions"][2]["score"] is None
    assert payload["parseMode"] == "fast"
    assert payload["preciseStats"]["engine"] == "fast"
    assert len(payload["analyses"]) == 3
    assert all(analysis["citations"] for analysis in payload["analyses"])
    # 错因只挂在错题上：正确 / 未批改的题不能带 errorType，否则报告会出现「正确 · 归因：方法缺失」
    assert payload["analyses"][0]["errorType"]
    assert payload["analyses"][1]["errorType"] is None
    assert payload["analyses"][2]["errorType"] is None
    assert payload["variants"]
    assert payload["summary"].startswith("本次识别 3 道题")
    assert payload["model"] == "mock"
    assert payload["promptVer"] == "v1"
    assert result["status"] in {"SUCCEEDED", "PARTIAL"}


def test_parse_mode_defaults_to_precise():
    from app.pipelines.orchestrator import _resolve_parse_mode

    assert _resolve_parse_mode({}) == "precise"
    assert _resolve_parse_mode({"parseMode": ""}) == "precise"
    assert _resolve_parse_mode({"parseMode": "turbo"}) == "precise"
    assert _resolve_parse_mode({"parseMode": "FAST"}) == "fast"
    assert _resolve_parse_mode({"parseMode": "precise"}) == "precise"


def test_mark_score_latex_passthrough_and_page_noise_filter():
    from app.pipelines.mark_detect import MARK_CORRECT, MARK_HALF, MARK_NONE, MARK_WRONG
    from app.pipelines.ocr_adapter import OcrBlock
    from app.pipelines.orchestrator import _filter_page_noise, _mark_score, _to_text_line
    from app.pipelines.structure import TextLine

    assert _mark_score(MARK_WRONG, 10) == 0
    assert _mark_score(MARK_HALF, 10) == 5
    assert _mark_score(MARK_CORRECT, 10) == 10
    assert _mark_score(MARK_NONE, 10) is None

    line = _to_text_line(OcrBlock("f(x)=x^2", (0, 0, 10, 10), 0.5, latex="x^2"))
    assert line.text == "$x^2$"
    assert line.latex == "x^2"
    assert line.ocr_raw_text == "f(x)=x^2"

    lines = [
        TextLine("第 1 页 共 2 页", 0, 0, 100, 10),
        TextLine("1. 已知函数", 0, 100, 100, 120),
        TextLine("2", 0, 140, 20, 148),
    ]
    kept = _filter_page_noise(lines, 150)
    assert [item.text for item in kept] == ["1. 已知函数"]
