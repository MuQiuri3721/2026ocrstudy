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
from app.pipelines.mark_detect import (
    MARK_CORRECT,
    MARK_HALF,
    MARK_WRONG,
    QuestionBox,
    detect_red_marks,
)
from app.pipelines.ocr_adapter import PaperParserAdapter, get_adapter
from app.pipelines.preprocess import preprocess
from app.pipelines.structure import TextLine, analyze_page
from app.pipelines.subject_templates import DEMO_BBOXES, demo_questions, subject_label
from app.rag.embedder import Embedder, get_embedder
from app.rag.index_reader import ChunkIndex
from app.rag.prerequisite import trace_root_causes
from app.rag.retriever import MultiSubjectRetriever, default_subjects_root

Emit = Callable[[str, int], None]

DEFAULT_SUBJECT = "math_high"
MOCK_CONFIDENCES = (0.95, 0.81, 0.58)


@dataclass
class OfflinePipeline:
    index: ChunkIndex | None
    embedder: Embedder
    llm: LlmClient
    adapter: PaperParserAdapter
    data_dir: Path
    retriever: MultiSubjectRetriever | None = None

    def run(self, payload: dict, emit: Emit | None = None) -> dict:
        def notify(stage: str, progress: int) -> None:
            if emit:
                emit(stage, progress)

        subject = _normalize_subject(payload.get("subject"))
        chunk_index = self._resolve_index(subject)

        notify("PARSING", 20)
        image = self._load_image(payload.get("filePath", ""))
        pre = preprocess(image, do_warp=False)

        parsed = self.adapter.parse(payload.get("filePath", ""))
        if getattr(self.adapter, "name", "") == "mock_demo":
            lines = [
                TextLine(text, *DEMO_BBOXES[index % len(DEMO_BBOXES)],
                         confidence=MOCK_CONFIDENCES[index % len(MOCK_CONFIDENCES)])
                for index, text in enumerate(demo_questions(subject))
            ]
        else:
            lines = [
                TextLine(block.text, *block.bbox, confidence=block.confidence)
                for block in parsed.blocks
            ]
        page = analyze_page(lines, page_width=image.shape[1])
        boxes = [
            QuestionBox(question["qid"], *[int(value) for value in question["bbox"]])
            for question in page["questions"]
        ]
        detections = {item.qid: item.mark for item in detect_red_marks(pre.processed, boxes)}

        notify("RETRIEVING", 55)
        analyses = []
        questions_out = []
        analyses_out = []
        variants_out = []
        covered_kps: set[str] = set()
        weak_points: list[str] = []
        mastery_observed: dict[str, float] = {}
        root_cause_flags: list[bool] = []
        refused = 0
        for question in page["questions"]:
            retrievals = chunk_index.search(question["text"], top_k=5)
            kp_code = retrievals[0].kp_code if retrievals else None
            outcome = analyze_with_guard(
                self.llm, self.embedder, question["text"], retrievals, subject=subject
            )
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
            questions_out.append(
                {
                    "qid": question["qid"],
                    "pageNo": 1,
                    "bbox": question["bbox"],
                    "bboxCoord": "processed",
                    "stem": question["text"],
                    "answerText": None,
                    "markType": _mark_type(detections.get(question["qid"])),
                    "score": _mark_score(detections.get(question["qid"])),
                    "fullScore": 6,
                    "ocrConfidence": question["confidence"],
                    "kpCodes": [kp_code] if kp_code else [],
                }
            )
            result_payload = outcome.payload or {}
            analyses_out.append(
                {
                    "qid": question["qid"],
                    "kpCode": kp_code,
                    "errorType": result_payload.get("error_type"),
                    "claims": result_payload.get("analysis") or [],
                    "citations": result_payload.get("citations") or [],
                    "rootCauseChain": [],
                    "minSupportSim": round(outcome.min_support_sim, 4),
                    "isRefused": outcome.is_refused,
                }
            )
            if kp_code:
                covered_kps.add(kp_code)
                mastery_observed[kp_code] = _mastery_estimate(detections.get(question["qid"]))
                if (outcome.is_refused or outcome.min_support_sim < 0.45) and kp_code not in weak_points:
                    weak_points.append(kp_code)
            root_cause_flags.append(
                detections.get(question["qid"]) in (MARK_WRONG, MARK_HALF) or outcome.is_refused
            )
            for variant in result_payload.get("variants") or []:
                variants_out.append(
                    {
                        "qid": question["qid"],
                        "kpCode": kp_code,
                        "difficulty": variant.get("difficulty", 1.0),
                        "stem": variant.get("stem", ""),
                        "answer": variant.get("answer", ""),
                        "explanation": variant.get("explanation", ""),
                    }
                )

        _fill_root_causes(analyses_out, root_cause_flags, mastery_observed,
                          self._load_prerequisites(subject))

        notify("GENERATING", 80)
        page_width, page_height = pre.raw_size
        processed_width, processed_height = pre.processed_size
        confidences = [q["confidence"] for q in page["questions"]]
        summary = (
            f"本次识别 {len(questions_out)} 道题，拒答 {refused} 道，"
            f"覆盖知识点 {len(covered_kps)} 个。"
        )
        result_payload = {
            "subject": subject,
            "subjectLabel": subject_label(subject),
            "pages": [
                {
                    "pageNo": 1,
                    "rawImagePath": payload.get("filePath", ""),
                    "processedImagePath": None,
                    "layout": page["layout"],
                    "rawWidth": page_width,
                    "rawHeight": page_height,
                    "processedWidth": processed_width,
                    "processedHeight": processed_height,
                    "avgConfidence": round(sum(confidences) / len(confidences), 3) if confidences else None,
                }
            ],
            "questions": questions_out,
            "analyses": analyses_out,
            "variants": variants_out,
            "summary": summary,
            "weakPoints": weak_points,
            "model": "mock" if getattr(self.llm, "mock", True) else getattr(self.llm, "model", "unknown"),
            "promptVer": "v1",
        }
        return {
            "layout": page["layout"],
            "questions": page["questions"],
            "analyses": analyses,
            "refused": refused,
            "status": "SUCCEEDED" if refused < max(1, len(analyses)) else "PARTIAL",
            "result": result_payload,
        }

    def _resolve_index(self, subject: str) -> ChunkIndex:
        if self.retriever is not None:
            return self.retriever.get(subject)
        if self.index is not None:
            return self.index
        raise ValueError("未配置知识索引：需要 index 或 retriever")

    def _load_prerequisites(self, subject: str) -> dict[str, list[str]]:
        repo_data = Path(__file__).resolve().parents[3] / "data" / "knowledge"
        candidates = [
            self.data_dir / "knowledge" / "subjects" / subject / "taxonomy.json",
            repo_data / "subjects" / subject / "taxonomy.json",
        ]
        if subject == DEFAULT_SUBJECT:
            candidates.append(self.data_dir / "knowledge" / "math_taxonomy.json")
            candidates.append(repo_data / "math_taxonomy.json")
        for path in candidates:
            if not path.exists():
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            return {
                point["code"]: list(point.get("prerequisites") or [])
                for point in data.get("points", [])
            }
        return {}

    def _load_image(self, file_path: str) -> np.ndarray:
        candidate = Path(file_path) if file_path else None
        if candidate and not candidate.is_absolute():
            candidate = self.data_dir / file_path
        if candidate and candidate.exists():
            data = np.fromfile(str(candidate), dtype=np.uint8)
            image = cv2.imdecode(data, cv2.IMREAD_COLOR)
            if image is not None:
                return image
        return np.full((1400, 1000, 3), 255, dtype=np.uint8)


def _normalize_subject(subject: str | None) -> str:
    return (subject or DEFAULT_SUBJECT).strip() or DEFAULT_SUBJECT


def _mastery_estimate(mark: str | None) -> float:
    return {MARK_WRONG: 0.2, MARK_HALF: 0.45, MARK_CORRECT: 0.9}.get(mark, 0.6)


def _fill_root_causes(
    analyses_out: list[dict],
    flags: list[bool],
    observed: dict[str, float],
    prerequisites: dict[str, list[str]],
) -> None:
    """对错题/半对题沿学科先修图 BFS 回溯疑似根因；未观测知识点用中性先验 0.5。"""
    if not prerequisites:
        return
    mastery = {code: 0.5 for code in prerequisites}
    mastery.update(observed)
    for entry, need in zip(analyses_out, flags):
        if not need or not entry.get("kpCode"):
            continue
        entry["rootCauseChain"] = trace_root_causes(
            entry["kpCode"], mastery, prerequisites, threshold=0.65, max_depth=3
        )


def _mark_type(mark: str | None) -> str:
    return {MARK_WRONG: "wrong", MARK_CORRECT: "correct", MARK_HALF: "half"}.get(mark, "none")


def _mark_score(mark: str | None, full_score: int = 6) -> int:
    if mark == MARK_WRONG:
        return 0
    if mark == MARK_HALF:
        return full_score // 2
    if mark == MARK_CORRECT:
        return full_score
    return 0


def _build_default() -> OfflinePipeline:
    data_dir = Path(settings.data_dir)
    embedder = get_embedder()

    retriever: MultiSubjectRetriever | None = None
    index: ChunkIndex | None = None
    subjects_root = default_subjects_root()
    if (subjects_root / "registry.json").exists():
        retriever = MultiSubjectRetriever(subjects_root=subjects_root, embedder=embedder)
    else:
        chunks_path = data_dir / "knowledge" / "chunks.json"
        if not chunks_path.exists():
            chunks_path = Path(__file__).resolve().parents[3] / "data" / "knowledge" / "chunks.json"
        index = ChunkIndex.load(chunks_path, embedder=embedder)

    llm = LlmClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
    )
    adapter = get_adapter(settings.ocr_provider if settings.ocr_provider in
                          ("baidu_paper", "baidu_general", "umi_ocr", "mock_demo") else "mock_demo")
    return OfflinePipeline(
        index=index, embedder=embedder, llm=llm, adapter=adapter,
        data_dir=data_dir, retriever=retriever,
    )


@lru_cache
def get_default_pipeline() -> OfflinePipeline:
    return _build_default()


def load_taxonomy(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
