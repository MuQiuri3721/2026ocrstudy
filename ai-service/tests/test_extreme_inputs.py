import time

import cv2
import numpy as np

from app.llm.client import LlmClient
from app.llm.guard import analyze_with_guard
from app.pipelines.mark_detect import MARK_NONE, QuestionBox, detect_red_marks
from app.pipelines.preprocess import preprocess
from app.pipelines.structure import TextLine, analyze_page
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import RetrievedChunk

WHITE_TINY = np.full((10, 10, 3), 255, dtype=np.uint8)


def test_preprocess_handles_degenerate_images():
    for image in (None, np.zeros((0, 0, 3), dtype=np.uint8), WHITE_TINY,
                  np.full((10, 10), 255, dtype=np.uint8)):
        result = preprocess(image)
        assert result.processed.shape[2] == 3
        assert result.processed.shape[0] >= 1
        assert result.processed.shape[1] >= 1
        assert result.masked.shape == result.processed.shape
        assert result.processed_size == (result.processed.shape[1], result.processed.shape[0])


def test_structure_handles_degenerate_inputs():
    assert analyze_page([], 0)["layout"] == "single_column"
    assert analyze_page([], 0)["questions"] == []
    assert analyze_page([], -1)["questions"] == []

    lines = [TextLine("1. 已知函数", 0, 0, 5, 5, confidence=0.5)]
    result = analyze_page(lines, page_width=10)
    assert result["layout"] == "single_column"
    assert result["questions"][0]["qid"] == "Q1"


def test_mark_detect_handles_degenerate_images():
    boxes = [QuestionBox("Q1", 0, 0, 10, 10)]
    empty = detect_red_marks(np.zeros((0, 0, 3), dtype=np.uint8), boxes)
    white = detect_red_marks(WHITE_TINY, boxes)
    gray = detect_red_marks(np.full((10, 10), 255, dtype=np.uint8), boxes)

    assert empty[0].mark == MARK_NONE
    assert white[0].mark == MARK_NONE
    assert gray[0].mark == MARK_NONE


def test_long_unicode_math_text_embedding_is_bounded():
    text = ("设函数 f(x)=∑_{n=1}^{∞} x^n/n!，求证 ∫_0^1 f(x)dx ≤ e-1，"
            "并讨论 α∈(0,π/2) 时 sinα+cosα 的取值范围。") * 120
    text = text[:5000]
    started = time.perf_counter()
    vectors = HashingEmbedder().encode([text])
    elapsed = time.perf_counter() - started

    assert vectors.shape == (1, 2048)
    assert np.isfinite(vectors).all()
    assert elapsed < 3.0


def test_guard_handles_long_stem_without_timeout():
    stem = "已知函数 f(x)=x^2-4x+3，∑∫√≤≥∈∞αβπ。" * 260
    assert len(stem) >= 5000
    chunk = RetrievedChunk(
        chunk_code="CHK-0002",
        kp_code="HS-M-FUNC-001",
        content="二次函数的单调性由对称轴决定，配方后可求最小值。",
        score=0.9,
    )

    started = time.perf_counter()
    outcome = analyze_with_guard(LlmClient(), HashingEmbedder(), stem, [chunk])
    elapsed = time.perf_counter() - started

    assert outcome.attempts <= 2
    assert outcome.passed is True
    assert elapsed < 5.0
