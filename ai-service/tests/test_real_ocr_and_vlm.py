"""真实 OCR（RapidOCR / 百度 / Umi-OCR）与真实 VLM / LLM OpenAI 兼容 HTTP 链路验证测试。"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import httpx
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.llm.client import LlmClient
from app.pipelines.ocr_adapter import (
    HttpAdapter,
    OcrBlock,
    RapidOcrAdapter,
    build_configured_adapter,
    is_paddleocr_available,
    is_rapidocr_available,
    make_baidu_requester,
    make_umi_ocr_requester,
)
from app.pipelines.orchestrator import OfflinePipeline
from app.pipelines.vlm_fallback import OpenAIVisionVlmClient
from app.rag.embedder import get_embedder
from app.rag.index_reader import RetrievedChunk
from app.rag.retriever import MultiSubjectRetriever, default_subjects_root


def _load_cjk_font(size: int = 30) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/simsun.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    ):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _render_real_exam_image(path: Path) -> None:
    """用真实中文字体渲染一张含两道计算机 408 题目与红笔叉号的清晰试卷 PNG。"""
    img = Image.new("RGB", (1100, 900), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    font_title = _load_cjk_font(34)
    font_body = _load_cjk_font(28)

    # 顶部页眉区（会被 OpenCV mask_pii 自动脱敏）
    draw.text((160, 18), "姓名：测试学生  学号：2026408001", fill=(30, 30, 30), font=font_body)
    draw.line([(60, 72), (1040, 72)], fill=(60, 60, 60), width=2)

    # 试卷正文（位于页眉 12% 之下，安全保留）
    draw.text((150, 155), "计算机专业基础综合诊断测试", fill=(20, 20, 20), font=font_title)
    draw.text((140, 260), "1. 简述虚拟内存页表项中的有效位与访问位的作用。", fill=(15, 15, 15), font=font_body)
    draw.text((140, 480), "2. 说明最小堆插入和删除堆顶的时间复杂度。", fill=(15, 15, 15), font=font_body)

    # 在第 1 题右侧画真实红笔判错叉号
    draw.line([(920, 250), (980, 310)], fill=(220, 25, 25), width=7)
    draw.line([(980, 250), (920, 310)], fill=(220, 25, 25), width=7)
    img.save(path, format="PNG")


@pytest.mark.skipif(not is_rapidocr_available(), reason="rapidocr-onnxruntime not installed")
def test_rapidocr_end_to_end_real_exam_image(tmp_path: Path):
    exam_img = tmp_path / "real_cs408_exam.png"
    _render_real_exam_image(exam_img)

    adapter = RapidOcrAdapter()
    ocr_res = adapter.parse(str(exam_img))
    assert ocr_res.provider == "rapidocr"
    assert len(ocr_res.blocks) >= 2
    full_text = " ".join(b.text for b in ocr_res.blocks)
    assert "虚拟内存" in full_text or "页表" in full_text
    assert "最小堆" in full_text or "时间复杂度" in full_text

    retriever = MultiSubjectRetriever(subjects_root=default_subjects_root(), embedder=get_embedder())
    pipeline = OfflinePipeline(
        index=None,
        embedder=get_embedder(),
        llm=LlmClient(mock=True),
        adapter=adapter,
        data_dir=tmp_path,
        retriever=retriever,
    )
    out = pipeline.run({"filePath": exam_img.name, "subject": "cs_408"})
    assert out["ocr_provider"] == "rapidocr"
    assert len(out["result"]["questions"]) >= 2
    assert out["result"]["pages"][0]["processedImagePath"] == "real_cs408_exam_processed.png"
    assert (tmp_path / "real_cs408_exam_processed.png").exists()
    # 原图未被修改或删除
    assert exam_img.exists()
    # 页眉 PII 姓名与学号已由 OpenCV pre.masked 物理遮盖，绝不进入识别题干与外呼
    all_stems = " ".join(q["stem"] for q in out["result"]["questions"])
    assert "测试学生" not in all_stems
    assert "2026408001" not in all_stems
    # 引用 100% 闭合于 cs_408 分片
    for analysis in out["result"]["analyses"]:
        for cite in analysis.get("citations") or []:
            for code in cite.get("chunk_codes") or []:
                assert code.startswith("CS_408-")


def test_openai_vision_vlm_client_refines_low_conf_crops():
    captured_requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_requests.append(
            {"url": str(request.url), "auth": request.headers.get("Authorization"), "body": body}
        )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": "1. 已知函数 $f(x)=x^2-4x+3$，求单调区间。"}}
                ]
            },
        )

    vlm = OpenAIVisionVlmClient(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key="sk-test-demo-key",
        model="qwen-vl-plus",
        transport=httpx.MockTransport(handler),
    )
    image = np.full((600, 900, 3), 255, dtype=np.uint8)
    blocks = [
        OcrBlock("1. 已知函数 f(x)=x^2-4x+3，求单调区间。", (50, 100, 800, 180), 0.52),
        OcrBlock("2. 高置信题目不送 VLM。", (50, 260, 800, 320), 0.96),
    ]
    updated, stats = vlm.refine_blocks_sync(image, blocks)

    assert len(captured_requests) == 1
    assert captured_requests[0]["url"] == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
    assert captured_requests[0]["auth"] == "Bearer sk-test-demo-key"
    content_parts = captured_requests[0]["body"]["messages"][0]["content"]
    assert content_parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert stats["checked"] == 1
    assert stats["adopted"] == 1
    assert "$f(x)=x^2-4x+3$" in updated[0].text
    assert updated[0].confidence >= 0.85
    assert updated[1].text == "2. 高置信题目不送 VLM。"


def test_baidu_and_umi_http_requesters_with_mock_transport(tmp_path: Path):
    img_path = tmp_path / "tiny.png"
    cv2.imwrite(str(img_path), np.full((120, 300, 3), 255, dtype=np.uint8))

    token_calls = 0

    def baidu_handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        if "oauth/2.0/token" in str(request.url):
            token_calls += 1
            return httpx.Response(200, json={"access_token": "tok_123", "expires_in": 3600})
        assert "doc_analysis" in str(request.url)
        return httpx.Response(
            200,
            json={
                "words_result": [
                    {
                        "words": "1. 牛顿第二定律 F=ma",
                        "location": {"left": 10, "top": 20, "width": 200, "height": 30},
                        "probability": {"average": 0.94},
                    }
                ]
            },
        )

    req = make_baidu_requester(
        "baidu_paper", "ak", "sk", transport=httpx.MockTransport(baidu_handler)
    )
    adapter = HttpAdapter("baidu_paper", req)
    res1 = adapter.parse(str(img_path))
    res2 = adapter.parse(str(img_path))
    assert token_calls == 1  # Token 缓存生效
    assert len(res1.blocks) == 1 and "牛顿第二定律" in res1.blocks[0].text
    assert len(res2.blocks) == 1

    def umi_handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://127.0.0.1:1224/api/ocr"
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "text": "2. 电磁感应定律",
                        "box": [[10, 10], [200, 10], [200, 40], [10, 40]],
                        "score": 0.91,
                    }
                ]
            },
        )

    umi_adapter = HttpAdapter(
        "umi_ocr", make_umi_ocr_requester("http://127.0.0.1:1224", transport=httpx.MockTransport(umi_handler))
    )
    umi_res = umi_adapter.parse(str(img_path))
    assert len(umi_res.blocks) == 1 and "电磁感应" in umi_res.blocks[0].text


def test_llm_client_strips_code_fence_and_handles_response_format_fallback():
    calls = 0

    def llm_handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        body = json.loads(request.content.decode("utf-8"))
        if calls == 1 and "response_format" in body:
            return httpx.Response(400, text="unsupported response_format parameter")
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '```json\n{"error_type":"概念混淆","analysis":[{"claim_id":"c1","text":"测试归因"}],"citations":[{"claim_id":"c1","chunk_codes":["CHK-1"]}],"variants":[]}\n```'
                        }
                    }
                ]
            },
        )

    client = LlmClient(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key="sk-test-llm",
        model="qwen-plus",
        transport=httpx.MockTransport(llm_handler),
    )
    chunks = [
        RetrievedChunk(
            chunk_code="CHK-1",
            kp_code="KP-1",
            content="虚拟内存通过页表实现逻辑地址到物理地址的映射。",
            score=0.92,
        )
    ]
    out = client.analyze("虚拟内存页表的作用是什么", chunks, subject="cs_408")
    assert calls == 2  # 400 自动降级重试无 response_format
    assert out["error_type"] == "概念混淆"
    assert out["citations"][0]["chunk_codes"] == ["CHK-1"]


def test_build_configured_adapter_auto_routing():
    mock_a = build_configured_adapter("mock_demo")
    assert mock_a.name == "mock_demo"

    if is_paddleocr_available():
        expected = "paddleocr"
    elif is_rapidocr_available():
        expected = "rapidocr"
    else:
        expected = None
    if expected:
        assert build_configured_adapter("auto").name == expected
    else:
        with pytest.raises(RuntimeError, match="OCR"):
            build_configured_adapter("auto")

    baidu_a = build_configured_adapter("auto", baidu_api_key="k", baidu_secret_key="s")
    assert baidu_a.name == "baidu_paper"


def test_formula_enhance_selects_medium_conf_formula_within_budget():
    from app.pipelines.ocr_adapter import has_formula_hint, select_vlm_candidates

    assert has_formula_hint("已知函数 f(x) = x² - 4x + 3")
    assert not has_formula_hint("请概括第三段的核心论点")

    blocks = [
        OcrBlock("1. 模糊低置信题干", (0, 0, 100, 30), 0.55),
        OcrBlock("2. 求 ∫ sin(x) dx = ?", (0, 40, 100, 70), 0.82),
        OcrBlock("3. 纯中文阅读理解段落", (0, 80, 100, 110), 0.80),
        OcrBlock("4. 高置信公式 y = 2x", (0, 120, 100, 150), 0.95),
    ]
    default_sel = select_vlm_candidates(blocks, formula_enhance=False)
    assert len(default_sel) == 1 and default_sel[0].confidence == 0.55

    enhanced_sel = select_vlm_candidates(blocks, formula_enhance=True)
    assert len(enhanced_sel) == 2
    assert enhanced_sel[0].confidence == 0.55  # 真正低置信依然绝对优先
    assert "sin(x)" in enhanced_sel[1].text


def test_socratic_three_step_tutor_and_hmac_endpoint():
    import time
    from fastapi.testclient import TestClient
    from app.core.security import sign
    from app.llm.socratic import generate_socratic_hint
    from app.main import app

    chunks = [
        RetrievedChunk("CS_408-0067", "CS408-OS-011", "虚拟内存页表项包含有效位与访问位。", 0.92)
    ]
    for step in (1, 2, 3):
        out = generate_socratic_hint(
            LlmClient(mock=True),
            stem="简述虚拟内存页表项中的有效位与访问位作用。",
            student_answer="只写了有效位",
            error_type="概念混淆",
            kp_name="虚拟内存",
            subject="cs_408",
            step=step,
            user_thought="有效位好像判断在不在内存里",
            retrievals=chunks,
            prereqs=["页表", "存储层次"],
        )
        assert out["step"] == step
        assert out["spoilerFree"] is (step < 3)
        assert out["citations"] == ["CS_408-0067"]
        assert len(out["guide"]) > 10 and len(out["question"]) > 5

    client = TestClient(app)
    body = json.dumps(
        {"stem": "简述虚拟内存页表项有效位作用", "subject": "cs_408", "step": 1, "kpName": "虚拟内存"}
    ).encode("utf-8")
    ts = str(int(time.time()))
    resp = client.post(
        "/internal/socratic",
        content=body,
        headers={"X-Timestamp": ts, "X-Sign": sign(ts, body), "X-Trace-Id": "tr-soc-1"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["step"] == 1
    assert data["spoilerFree"] is True
    assert all(c.startswith("CS_408-") for c in data["citations"])

