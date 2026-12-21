import asyncio
from pathlib import Path

import httpx
import numpy as np

from app.llm.client import LlmClient
from app.pipelines.ocr_adapter import MockDemoAdapter, OcrBlock
from app.pipelines.orchestrator import OfflinePipeline
from app.pipelines.structure import TextLine, analyze_page
from app.pipelines.vlm_fallback import (
    OpenAIVisionVlmClient,
    VlmCandidate,
    has_latex_formula,
    precise_read_questions,
    refine_with_vlm,
)
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import Chunk, ChunkIndex


def test_has_latex_formula_detects_math_markers():
    assert has_latex_formula(r"解方程 $2^{x-1}=8$") is True
    assert has_latex_formula(r"\frac{1}{2} + x^2") is True
    assert has_latex_formula("这是一段普通语文阅读题文本") is False
    assert has_latex_formula("") is False


def test_formula_conflict_adopts_vlm_while_flagging_review_and_preserving_ocr():
    image = np.full((300, 500, 3), 255, dtype=np.uint8)
    blocks = [
        OcrBlock("1. f(x)=l/x 乱码", (20, 40, 460, 100), 0.52),
        OcrBlock("2. 已知函数图像经过原点", (20, 140, 460, 190), 0.55),
    ]

    async def fake_handler(request: httpx.Request) -> httpx.Response:
        # 第一次返回含 LaTeX 的公式（与 garbled OCR 差异 > 0.5），第二次返回纯文本差异
        import json

        body = json.loads(request.content)
        text = body["messages"][0]["content"][0]["text"]
        assert "LaTeX" in text
        fake_handler.calls += 1
        content = (
            r"1. $\int_0^1 \frac{dx}{x^2+1}$"
            if fake_handler.calls == 1
            else "2. 这道题被完全改写了另一个无关的中文长句"
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    fake_handler.calls = 0

    client = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        model="qwen-vl-ocr",
        transport=httpx.MockTransport(fake_handler),
    )
    updated, stats = client.refine_blocks_sync(image, blocks)

    assert stats["checked"] == 2
    assert stats["adopted"] == 1
    assert stats["review_flagged"] == 2

    # 第 1 块是公式冲突：采用 VLM LaTeX，同时保留 OCR 原文并标待校对
    assert updated[0].text == r"1. $\int_0^1 \frac{dx}{x^2+1}$"
    assert updated[0].vlm_candidate == r"1. $\int_0^1 \frac{dx}{x^2+1}$"
    assert updated[0].ocr_raw_text == "1. f(x)=l/x 乱码"
    assert updated[0].needs_review is True
    assert updated[0].review_reason == "vlm_formula_conflict"

    # 第 2 块是纯文本冲突：保留 OCR 原文，同时不丢弃 VLM 候选
    assert updated[1].text == "2. 已知函数图像经过原点"
    assert updated[1].vlm_candidate == "2. 这道题被完全改写了另一个无关的中文长句"
    assert updated[1].ocr_raw_text == "2. 已知函数图像经过原点"
    assert updated[1].needs_review is True
    assert updated[1].review_reason == "vlm_conflict"


def test_vlm_failure_records_vlm_failed_reason():
    candidate = VlmCandidate(OcrBlock("1. 题干", (0, 0, 20, 20), 0.5), np.zeros((20, 20, 3), dtype=np.uint8))

    async def failing_vlm(_crop):
        raise TimeoutError("timeout")

    results = asyncio.run(refine_with_vlm([candidate], failing_vlm))
    assert results[0].adopted is False
    assert results[0].needs_review is True
    assert results[0].review_reason == "vlm_failed"


def test_structure_propagates_dual_candidates_to_question():
    lines = [
        TextLine(
            "1. 解方程 2^(x-l)=8",
            40,
            50,
            600,
            85,
            confidence=0.58,
            vlm_candidate=r"1. 解方程 $2^{x-1}=8$",
            ocr_raw_text="1. 解方程 2^(x-l)=8",
            needs_review=True,
            review_reason="vlm_conflict",
            vlm_edit_ratio=0.615,
        ),
        TextLine(
            "x-l=3, x=4",
            110,
            100,
            400,
            135,
            confidence=0.62,
            vlm_candidate=r"$x - 1 = 3 \Rightarrow x = 4$",
            ocr_raw_text="x-l=3, x=4",
            needs_review=True,
            review_reason="vlm_formula_conflict",
            vlm_edit_ratio=0.55,
        ),
    ]
    page = analyze_page(lines, page_width=800)
    assert len(page["questions"]) == 1
    q = page["questions"][0]
    assert q["original_stem"] == "1. 解方程 2^(x-l)=8"
    assert q["vlm_candidate_stem"] == r"1. 解方程 $2^{x-1}=8$"
    assert q["original_answer"] == "x-l=3, x=4"
    assert q["vlm_candidate_answer"] == r"$x - 1 = 3 \Rightarrow x = 4$"
    assert q["needs_review"] is True
    assert q["review_reason"] == "vlm_conflict"
    assert q["vlm_edit_ratio"] == 0.615


def test_agent_only_mode_uses_proofread_questions_without_ocr(tmp_path: Path):
    embedder = HashingEmbedder(dim=64)
    chunks = [
        Chunk(
            chunk_code="CHK-0001",
            kp_code="HS-M-DER-003",
            content="导数大于零的区间函数递增，求单调区间先求导并解不等式。",
        )
    ]
    chunk_index = ChunkIndex.build(chunks, embedder=embedder)

    class FailingAdapter(MockDemoAdapter):
        def parse(self, image_path: str):
            raise AssertionError("agent_only 模式不应该重新触发 OCR")

    pipeline = OfflinePipeline(
        index=chunk_index,
        embedder=embedder,
        llm=LlmClient(api_key=""),
        adapter=FailingAdapter(),
        data_dir=tmp_path,
    )
    payload = {
        "mode": "agent_only",
        "taskNo": "T-AGENT-ONLY-1",
        "subject": "math_high",
        "pages": [{"pageNo": 1, "rawImagePath": "demo/paper-1.png", "layout": "single_column"}],
        "questions": [
            {
                "qid": "Q3",
                "pageNo": 1,
                "bbox": [80, 120, 800, 260],
                "bboxCoord": "processed",
                "stem": "人工校对后题干：求函数 f(x)=x^3-3x 的单调递增区间。",
                "originalStem": "原 OCR 错字题干",
                "answerText": "人工补全作答：x<-1 或 x>1",
                "originalAnswer": "原 OCR 作答",
                "markType": "wrong",
                "score": 0,
                "fullScore": 12,
                "ocrConfidence": 0.58,
                "needsReview": False,
            }
        ],
    }

    res = pipeline.run(payload)
    qs = res["result"]["questions"]
    assert len(qs) == 1
    assert qs[0]["stem"].startswith("人工校对后题干")
    assert qs[0]["originalStem"] == "原 OCR 错字题干"
    assert qs[0]["answerText"] == "人工补全作答：x<-1 或 x>1"
    assert qs[0]["markType"] == "wrong"
    assert qs[0]["fullScore"] == 12
    assert res["result"]["analyses"][0]["kpCode"] == "HS-M-DER-003"


def test_precise_read_questions_handles_empty_and_valid_crops():
    image = np.full((120, 200, 3), 255, dtype=np.uint8)

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": r"\(x^2+1\)"}}]})

    client = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        model="qwen-vl-ocr",
        transport=httpx.MockTransport(handler),
    )
    out = precise_read_questions(client, image, [(10, 10, 180, 100), (0, 0, 2, 2)])
    assert out[0] == {"stem": "$x^2+1$", "answer": ""}
    assert out[1] is None


def test_vlm_budget_is_configurable_beyond_hardcoded_five():
    image = np.full((800, 800, 3), 255, dtype=np.uint8)
    blocks = [
        OcrBlock(f"题{index}", (10, 10 + index * 80, 200, 60 + index * 80), 0.5, page_no=1)
        for index in range(7)
    ]
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"choices": [{"message": {"content": "识别文本"}}]})

    client = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        max_crops=7,
        max_crops_per_page=7,
        concurrency=3,
        transport=httpx.MockTransport(handler),
    )
    updated, stats = client.refine_blocks_sync(image, blocks)

    assert client.max_crops == 7
    assert len(updated) == 7
    assert stats["checked"] == 7
    assert calls == 7


def test_precise_read_questions_respects_budget_and_reuses_client():
    image = np.full((160, 240, 3), 255, dtype=np.uint8)
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={"choices": [{"message": {"content": "题干文本"}}]})

    client = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        transport=httpx.MockTransport(handler),
    )
    boxes = [(10, 10, 180, 80), (10, 90, 180, 150)]
    out = precise_read_questions(client, image, boxes, max_questions=1)

    assert out[0]["stem"] == "题干文本"
    assert out[0]["answer"] == ""
    assert out[1] is None
    assert calls == 1


def test_precise_read_questions_splits_printed_stem_and_handwritten_answer():
    image = np.full((160, 240, 3), 255, dtype=np.uint8)

    def handler(request: httpx.Request) -> httpx.Response:
        payload = '```json\n{"stem": "3. 求 f(x)=x^2-4x 的单调区间", "answer": "f\'(x)=2x-4，x<2 递减"}\n```'
        return httpx.Response(200, json={"choices": [{"message": {"content": payload}}]})

    client = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        transport=httpx.MockTransport(handler),
    )
    out = precise_read_questions(client, image, [(10, 10, 220, 140)])

    assert out[0]["stem"] == "3. 求 f(x)=x^2-4x 的单调区间"
    assert out[0]["answer"] == "f'(x)=2x-4，x<2 递减"


def test_parse_question_parts_handles_nested_model_response_without_showing_python_dict():
    import json
    from app.pipelines.vlm_fallback import parse_question_parts

    raw = json.dumps({"stem": {"question": {"text": "已知函数 f(x)=x^2，求单调区间。"}, "option": []},
                      "answer": {"text": "在正半轴递增。"}}, ensure_ascii=False)
    parsed = parse_question_parts(raw)
    assert parsed["stem"] == "已知函数 f(x)=x^2，求单调区间。"
    assert parsed["answer"] == "在正半轴递增。"
    assert "'question'" not in parsed["stem"]


def test_parse_question_parts_does_not_turn_unrecognized_objects_into_question_text():
    from app.pipelines.vlm_fallback import parse_question_parts

    assert parse_question_parts('{"stem":{"unexpected":42},"answer":null}') == {"stem": "", "answer": ""}


def test_parse_question_parts_repairs_unescaped_latex_in_json():
    from app.pipelines.vlm_fallback import parse_question_parts

    # 模拟 VLM 输出单反斜杠 LaTeX JSON：\frac/\theta/\beta/\right/\nabla/\sqrt
    raw = (
        '{"stem": "1. 计算 $\\frac{1}{2} + \\sqrt{5} \\times \\theta \\le \\nabla f$", '
        '"answer": "解：由 $\\beta = \\left(\\right)$ 得 $\\int_0^1 x\\,dx = \\frac{1}{2}$\\n答：正确"}'
    )
    # 构造真实的单反斜杠原始串（含 \f -> formfeed、\t -> tab、\b -> backspace、\r -> CR）
    unescaped_raw = raw.replace("\\\\", "\\")
    parsed = parse_question_parts(unescaped_raw)

    assert r"\frac{1}{2}" in parsed["stem"]
    assert r"\sqrt{5}" in parsed["stem"]
    assert r"\times" in parsed["stem"]
    assert r"\theta" in parsed["stem"]
    assert r"\le" in parsed["stem"]
    assert r"\nabla" in parsed["stem"]
    assert "\x0c" not in parsed["stem"] and "\x08" not in parsed["answer"] and "\r" not in parsed["answer"]
    assert r"\beta" in parsed["answer"]
    assert r"\right" in parsed["answer"]
    assert r"\int_0^1" in parsed["answer"]
    assert "\n答：正确" in parsed["answer"]


def test_precise_mode_populates_vlm_candidate_answer_for_review_drawer(tmp_path: Path):
    class SimpleStemAndHandwritingAdapter:
        name = "stub_ocr"

        def parse_image(self, image, page_no: int = 1):
            from types import SimpleNamespace

            return SimpleNamespace(
                blocks=[
                    OcrBlock("1. 求定积分值", (40, 40, 500, 90), 0.92, page_no=page_no),
                    OcrBlock("解：x=1/2", (90, 100, 420, 150), 0.88, page_no=page_no),
                ]
            )

    def handler(request: httpx.Request) -> httpx.Response:
        content = r'{"stem": "1. 求定积分 $\int_0^1 x\,dx$", "answer": "$\frac{1}{2}$"}'
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    image_file = tmp_path / "paper.png"
    import cv2

    cv2.imwrite(str(image_file), np.full((300, 600, 3), 255, dtype=np.uint8))

    embedder = HashingEmbedder(dim=64)
    chunk_index = ChunkIndex.build(
        [Chunk(chunk_code="CHK-M-01", kp_code="CM-INT-01", content="定积分计算公式与牛顿莱布尼茨公式。")],
        embedder=embedder,
    )
    vlm = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        transport=httpx.MockTransport(handler),
    )
    pipeline = OfflinePipeline(
        index=chunk_index,
        embedder=embedder,
        llm=LlmClient(api_key=""),
        adapter=SimpleStemAndHandwritingAdapter(),
        data_dir=tmp_path,
        vlm=vlm,
    )
    res = pipeline.run(
        {"taskNo": "T-PRECISE-ANS", "subject": "college_math", "filePath": str(image_file), "parseMode": "precise"}
    )
    q = res["result"]["questions"][0]
    assert q["answerText"] == r"$\frac{1}{2}$"
    assert q["vlmCandidateAnswer"] == r"$\frac{1}{2}$"
    assert q["originalAnswer"] == "解：x=1/2"


def test_precise_mode_backfills_real_qid_from_vlm_stem(tmp_path: Path):
    class MisnumberedAdapter:
        name = "stub_ocr"

        def parse_image(self, image, page_no: int = 1):
            from types import SimpleNamespace

            return SimpleNamespace(
                blocks=[
                    OcrBlock("(1) 技术处理前后水中杂质", (140, 140, 500, 190), 0.85, page_no=page_no),
                    OcrBlock("13. 某化工厂试验数据如下", (56, 412, 680, 460), 0.92, page_no=page_no),
                ]
            )

    def handler(request: httpx.Request) -> httpx.Response:
        handler.idx += 1
        stem = "12. 某水厂在对天然水技术处理前后分别取样" if handler.idx == 1 else "13. 某化工厂试验数据如下"
        return httpx.Response(200, json={"choices": [{"message": {"content": f'{{"stem": "{stem}", "answer": ""}}'}}]})

    handler.idx = 0
    image_file = tmp_path / "paper_qid.png"
    import cv2

    cv2.imwrite(str(image_file), np.full((600, 768, 3), 255, dtype=np.uint8))

    embedder = HashingEmbedder(dim=64)
    chunk_index = ChunkIndex.build(
        [Chunk(chunk_code="CHK-M-02", kp_code="CM-STAT-01", content="假设检验样本方差与 t 检验。")],
        embedder=embedder,
    )
    vlm = OpenAIVisionVlmClient(
        base_url="https://example.com/v1",
        api_key="sk-test",
        transport=httpx.MockTransport(handler),
    )
    pipeline = OfflinePipeline(
        index=chunk_index,
        embedder=embedder,
        llm=LlmClient(api_key=""),
        adapter=MisnumberedAdapter(),
        data_dir=tmp_path,
        vlm=vlm,
    )
    res = pipeline.run(
        {"taskNo": "T-QID-BACKFILL", "subject": "college_math", "filePath": str(image_file), "parseMode": "precise"}
    )
    qids = [q["qid"] for q in res["result"]["questions"]]
    assert qids == ["Q12", "Q13"]


def test_build_precise_vlm_boxes_expands_top_preamble_and_inter_question_gap():
    from app.pipelines.orchestrator import _build_precise_vlm_boxes

    normalized = [
        {"qid": "Q1", "column": 0, "bbox": [145, 140, 537, 376], "preamble": "12. 某水厂样本数据..."},
        {"qid": "Q2", "column": 0, "bbox": [56, 412, 699, 890]},
    ]
    boxes = _build_precise_vlm_boxes(normalized, "single_column", img_w=768, img_h=1024, header_y2=51)
    assert boxes[0] == (30, 51, 721, 410)
    assert boxes[1] == (30, 412, 721, 914)


def test_refine_masked_image_protects_pii_and_preserves_top_question():
    from types import SimpleNamespace
    from app.pipelines.orchestrator import _refine_masked_image_for_local_ocr
    from app.pipelines.preprocess import preprocess

    img = np.full((1000, 800, 3), 255, dtype=np.uint8)
    img[55:75, 60:400] = 0
    pre = preprocess(img, do_warp=False)

    class StubLocalOcr:
        name = "rapidocr"

        def __init__(self, text: str):
            self._text = text

        def parse_image(self, image, page_no: int = 1):
            return SimpleNamespace(blocks=[OcrBlock(self._text, (60, 5, 400, 25), 0.9, page_no=page_no)])

    kept_mask, kept_y2 = _refine_masked_image_for_local_ocr(pre, StubLocalOcr("姓名：张三 学号：202501"))
    assert kept_y2 == 80
    assert int(kept_mask[60, 100, 0]) == 255

    relaxed_mask, relaxed_y2 = _refine_masked_image_for_local_ocr(
        pre, StubLocalOcr("12. 某水厂在对天然水技术处理前后分别取样")
    )
    assert relaxed_y2 == 48
    assert int(relaxed_mask[60, 100, 0]) < 255
