import asyncio

import cv2
import numpy as np
import pytest

from app.pipelines.mark_detect import (
    MARK_CORRECT,
    MARK_HALF,
    MARK_NONE,
    MARK_WRONG,
    QuestionBox,
    detect_red_marks,
)
from app.pipelines.ocr_adapter import (
    OcrBlock,
    get_adapter,
    parse_baidu_paper,
    route_confidence,
    select_vlm_candidates,
)
from app.pipelines.pdf_loader import load_pdf, parse_page_range
from app.pipelines.preprocess import (
    detect_document_quad,
    mask_pii,
    normalize_illumination,
    preprocess,
)
from app.pipelines.structure import TextLine, analyze_page, question_number
from app.pipelines.vlm_fallback import (
    VlmCandidate,
    build_candidates,
    edit_distance_ratio,
    refine_with_vlm,
)


def line(text: str, y1: float, y2: float, x1: float, x2: float) -> TextLine:
    return TextLine(text=text, x1=x1, y1=y1, x2=x2, y2=y2, confidence=0.9)


class TestPreprocess:
    def test_detects_and_warps_document_quad(self):
        image = np.zeros((600, 800, 3), dtype=np.uint8)
        polygon = np.array([[80, 60], [720, 40], [760, 560], [60, 580]], dtype=np.int32)
        cv2.fillConvexPoly(image, polygon, (255, 255, 255))

        quad = detect_document_quad(image)
        assert quad is not None

        result = preprocess(image)
        assert result.warped is True
        assert result.processed.shape[0] > 0
        assert result.processed_size == (result.processed.shape[1], result.processed.shape[0])

    def test_mask_covers_header_and_sealing_line(self):
        image = np.full((200, 300, 3), 128, dtype=np.uint8)
        masked, boxes = mask_pii(image)

        assert masked[0, 0].tolist() == [255, 255, 255]
        assert masked[199, 299].tolist() == [255, 255, 255]
        assert {box.reason for box in boxes} == {"header", "sealing_line"}

    def test_illumination_normalization_keeps_shape(self):
        gradient = np.tile(np.linspace(60, 220, 320, dtype=np.uint8), (240, 1))
        image = cv2.cvtColor(gradient, cv2.COLOR_GRAY2BGR)

        normalized = normalize_illumination(image)

        assert normalized.shape == image.shape
        assert normalized.dtype == np.uint8
        assert float(normalized.std()) > 0


class TestStructure:
    def test_analyze_page_reports_double_column(self):
        lines = []
        for index, number in enumerate([1, 2, 3]):
            lines.append(line(f"{number}. 左栏题目", 10 + index * 60, 20 + index * 60, 50, 450))
        for index, number in enumerate([4, 5, 6]):
            lines.append(line(f"{number}. 右栏题目", 10 + index * 60, 20 + index * 60, 540, 940))

        result = analyze_page(lines, page_width=1000)

        assert result["layout"] == "double_column"
        assert [q["qid"] for q in result["questions"]] == ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]

    def test_question_number_supports_multiple_forms(self):
        assert question_number("第1题 已知函数") == 1
        assert question_number("（2）求最大值") == 2
        assert question_number("3、解方程") == 3
        assert question_number("解答步骤无编号") is None


class TestMarkDetect:
    def _image_with_marks(self) -> np.ndarray:
        image = np.full((320, 560, 3), 255, dtype=np.uint8)
        cv2.line(image, (60, 60), (120, 120), (0, 0, 255), 4)
        cv2.line(image, (120, 60), (60, 120), (0, 0, 255), 4)
        check = np.array([[195, 255], [215, 270], [250, 210]], dtype=np.int32)
        cv2.polylines(image, [check], False, (0, 0, 255), 6)
        cv2.circle(image, (370, 70), 28, (0, 0, 255), 4)
        return image

    def test_classifies_cross_check_and_circle(self):
        image = self._image_with_marks()
        # 三题纵向不重叠：题带以相邻题中点切分，标记落在各自题带内
        boxes = [
            QuestionBox("Q1", 40, 40, 140, 140),
            QuestionBox("Q2", 170, 190, 290, 300),
            QuestionBox("Q3", 320, 30, 430, 130),
        ]

        results = {r.qid: r.mark for r in detect_red_marks(image, boxes)}

        assert results["Q1"] == MARK_WRONG
        assert results["Q2"] == MARK_CORRECT
        assert results["Q3"] == MARK_HALF

    def test_grayscale_returns_none(self):
        gray = cv2.cvtColor(self._image_with_marks(), cv2.COLOR_BGR2GRAY)
        gray_bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        boxes = [QuestionBox("Q1", 40, 40, 140, 140)]

        results = detect_red_marks(gray_bgr, boxes)

        assert results[0].mark == MARK_NONE

    def test_skin_toned_and_dark_red_blobs_are_not_marks(self):
        image = np.full((400, 500, 3), 255, dtype=np.uint8)

        def bgr_of(hsv):
            return tuple(int(v) for v in cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0])

        # 肤色手指：色相在红色区间但饱和度只有 ~90
        cv2.circle(image, (150, 150), 45, bgr_of((7, 90, 235)), 6)
        # 暗色桌面：亮度只有 ~70
        cv2.ellipse(image, (380, 300), (60, 40), 0, 0, 360, bgr_of((5, 180, 70)), -1)
        boxes = [
            QuestionBox("Q1", 90, 100, 210, 200),
            QuestionBox("Q2", 300, 250, 460, 350),
        ]

        results = {item.qid: item.mark for item in detect_red_marks(image, boxes)}

        assert results["Q1"] == MARK_NONE
        assert results["Q2"] == MARK_NONE

    def test_preprocessed_thin_circle_is_half(self):
        image = np.full((1000, 800, 3), 255, dtype=np.uint8)
        cv2.line(image, (760, 128), (804, 172), (0, 0, 255), 6)
        cv2.line(image, (804, 128), (760, 172), (0, 0, 255), 6)
        cv2.polylines(image, [np.array([[756, 350], [776, 370], [806, 322]], np.int32)],
                      False, (0, 0, 255), 6)
        cv2.circle(image, (784, 550), 24, (0, 0, 255), 4)
        processed = preprocess(image).processed
        boxes = [
            QuestionBox("Q1", 80, 120, 900, 180),
            QuestionBox("Q2", 80, 320, 900, 380),
            QuestionBox("Q3", 80, 520, 900, 580),
        ]

        results = {item.qid: item.mark for item in detect_red_marks(processed, boxes)}

        assert results["Q1"] == MARK_WRONG
        assert results["Q2"] == MARK_CORRECT
        assert results["Q3"] == MARK_HALF


class TestOcrAdapter:
    def test_confidence_routing_thresholds(self):
        assert route_confidence(0.95) == "accept"
        assert route_confidence(0.80) == "review"
        assert route_confidence(0.60) == "vlm"

    def test_parse_baidu_paper_payload(self):
        payload = {
            "words_result": [
                {
                    "words": "1. 已知函数",
                    "location": {"left": 10, "top": 20, "width": 100, "height": 30},
                    "probability": {"average": 0.93},
                }
            ]
        }

        result = parse_baidu_paper(payload)

        assert result.provider == "baidu_paper"
        assert len(result.blocks) == 1
        assert result.blocks[0].bbox == (10.0, 20.0, 110.0, 50.0)

    def test_mock_adapter_returns_demo_blocks(self):
        adapter = get_adapter("mock_demo")
        result = adapter.parse("ignored.png")

        assert len(result.blocks) == 3
        assert min(block.confidence for block in result.blocks) < 0.70

    def test_vlm_candidate_limits(self):
        blocks = []
        for page in (1, 2):
            for index in range(4):
                blocks.append(OcrBlock(f"低置信 {page}-{index}", (0, 0, 10, 10), 0.5, page_no=page))

        selected = select_vlm_candidates(blocks)

        assert len(selected) <= 5
        assert sum(1 for b in selected if b.page_no == 1) <= 3
        assert sum(1 for b in selected if b.page_no == 2) <= 3


class TestVlmFallback:
    def test_edit_distance_ratio(self):
        assert edit_distance_ratio("abc", "abc") == 0.0
        assert edit_distance_ratio("abc", "abd") > 0
        assert edit_distance_ratio("", "abc") == 1.0

    def test_build_candidates_caps_at_five(self):
        image = np.full((400, 400, 3), 255, dtype=np.uint8)
        blocks = [
            OcrBlock(
                f"块{index}",
                (10, 10 + (index % 5) * 60, 300, 60 + (index % 5) * 60),
                0.5,
                page_no=1 if index < 3 else 2,
            )
            for index in range(6)
        ]

        candidates = build_candidates(image, blocks)

        assert len(candidates) == 5

    def test_conflict_marks_needs_review(self):
        candidate = VlmCandidate(OcrBlock("原题文本", (0, 0, 10, 10), 0.5), np.zeros((10, 10, 3), dtype=np.uint8))

        async def fake_vlm(crop):
            return "完全不同的识别结果"

        results = asyncio.run(refine_with_vlm([candidate], fake_vlm))

        assert results[0].needs_review is True
        assert results[0].adopted is False

    def test_consistent_result_is_adopted(self):
        candidate = VlmCandidate(OcrBlock("1. 已知函数", (0, 0, 10, 10), 0.5), np.zeros((10, 10, 3), dtype=np.uint8))

        async def fake_vlm(crop):
            return "1.  已知函数"

        results = asyncio.run(refine_with_vlm([candidate], fake_vlm))

        assert results[0].adopted is True
        assert results[0].needs_review is False

    def test_concurrency_is_bounded(self):
        candidates = [
            VlmCandidate(OcrBlock(f"块{index}", (0, 0, 10, 10), 0.5), np.zeros((10, 10, 3), dtype=np.uint8))
            for index in range(5)
        ]
        state = {"active": 0, "peak": 0}

        async def fake_vlm(crop):
            state["active"] += 1
            state["peak"] = max(state["peak"], state["active"])
            await asyncio.sleep(0.02)
            state["active"] -= 1
            return "文本"

        asyncio.run(refine_with_vlm(candidates, fake_vlm, concurrency=3))

        assert state["peak"] <= 3

    def test_over_limit_raises(self):
        candidates = [
            VlmCandidate(OcrBlock(f"块{index}", (0, 0, 10, 10), 0.5), np.zeros((10, 10, 3), dtype=np.uint8))
            for index in range(6)
        ]

        async def fake_vlm(crop):
            return "文本"

        with pytest.raises(ValueError):
            asyncio.run(refine_with_vlm(candidates, fake_vlm))


class TestPdfLoader:
    def test_parse_page_range(self):
        assert parse_page_range("1-3,5", 5) == [1, 2, 3, 5]
        assert parse_page_range("3-1", 5) == [1, 2, 3]
        assert parse_page_range(None, 2) == [1, 2]
        assert parse_page_range("9-10", 5) == []

    def test_load_pdf_renders_selected_pages(self, tmp_path):
        from pypdf import PdfWriter

        writer = PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=300, height=400)
        pdf_path = tmp_path / "sample.pdf"
        with pdf_path.open("wb") as handle:
            writer.write(handle)

        pages = load_pdf(pdf_path, dpi=72, page_range="1-2")

        assert len(pages) == 2
        assert pages[0].image.shape[2] == 3
        assert pages[0].image.shape[0] > 0
