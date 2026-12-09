from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from app.core.config import settings
from app.llm.client import LlmClient
from app.llm.guard import analyze_with_guard
from app.pipelines.ocr_adapter import PaperParserAdapter, get_adapter
from app.pipelines.preprocess import preprocess
from app.pipelines.structure import TextLine, analyze_page
from app.rag.embedder import Embedder, get_embedder
from app.rag.index_reader import ChunkIndex

Emit = Callable[[str, int], None]


@dataclass
class OfflinePipeline:
    index: ChunkIndex
    embedder: Embedder
    llm: LlmClient
    adapter: PaperParserAdapter
    data_dir: Path

    def run(self, payload: dict, emit: Emit | None = None) -> dict:
        def notify(stage: str, progress: int) -> None:
            if emit:
                emit(stage, progress)

        notify("PARSING", 20)
        image = self._load_image(payload.get("filePath", ""))
        preprocess(image, do_warp=False)

        parsed = self.adapter.parse(payload.get("filePath", ""))
        lines = [
            TextLine(block.text, *block.bbox, confidence=block.confidence)
            for block in parsed.blocks
        ]
        page = analyze_page(lines, page_width=image.shape[1])

        notify("RETRIEVING", 55)
        analyses = []
        refused = 0
        for question in page["questions"]:
            retrievals = self.index.search(question["text"], top_k=5)
            kp_code = retrievals[0].kp_code if retrievals else None
            outcome = analyze_with_guard(self.llm, self.embedder, question["text"], retrievals)
            if outcome.is_refused:
                refused += 1
            analyses.append(
                {
                    "qid": question["qid"],
                    "kp_code": kp_code,
                    "is_refused": outcome.is_refused,
                    "attempts": outcome.attempts,
                    "min_support_sim": round(outcome.min_support_sim, 4),
                    "reason": outcome.reason,
                    "payload": outcome.payload,
                }
            )

        notify("GENERATING", 80)
        return {
            "layout": page["layout"],
            "questions": page["questions"],
            "analyses": analyses,
            "refused": refused,
            "status": "SUCCEEDED" if refused < max(1, len(analyses)) else "PARTIAL",
        }

    def _load_image(self, file_path: str) -> np.ndarray:
        candidate = Path(file_path) if file_path else None
        if candidate and not candidate.is_absolute():
            candidate = self.data_dir / file_path
        if candidate and candidate.exists():
            image = cv2.imread(str(candidate))
            if image is not None:
                return image
        return np.full((1400, 1000, 3), 255, dtype=np.uint8)


def _build_default() -> OfflinePipeline:
    data_dir = Path(settings.data_dir)
    chunks_path = data_dir / "knowledge" / "chunks.json"
    taxonomy_path = data_dir / "knowledge" / "math_taxonomy.json"
    if not chunks_path.exists():
        fallback = Path(__file__).resolve().parents[3] / "data" / "knowledge" / "chunks.json"
        chunks_path = fallback
        taxonomy_path = fallback.parent / "math_taxonomy.json"

    embedder = get_embedder()
    index = ChunkIndex.load(chunks_path, embedder=embedder)
    llm = LlmClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )
    adapter = get_adapter(settings.ocr_provider if settings.ocr_provider in
                          ("baidu_paper", "baidu_general", "umi_ocr", "mock_demo") else "mock_demo")
    return OfflinePipeline(index=index, embedder=embedder, llm=llm, adapter=adapter, data_dir=data_dir)


@lru_cache
def get_default_pipeline() -> OfflinePipeline:
    return _build_default()


def load_taxonomy(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
