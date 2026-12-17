import json
from functools import lru_cache
from pathlib import Path

import pytest

from app.llm.client import LlmClient
from app.llm.prompts import build_user_prompt
from app.pipelines.ocr_adapter import MockDemoAdapter
from app.pipelines.orchestrator import OfflinePipeline
from app.pipelines.subject_templates import SUBJECT_LABELS, demo_questions, subject_label
from app.rag.embedder import Embedder, HashingEmbedder, OnnxEmbedder
from app.rag.retriever import MultiSubjectRetriever

DATA = Path(__file__).resolve().parents[2] / "data" / "knowledge"
SUBJECTS = DATA / "subjects"
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "bge-small-zh-v1.5"
SUBJECT_CODES = ["math_high", "physics_high", "cs_408", "english_high"]


@lru_cache(maxsize=1)
def _embedder() -> Embedder:
    """仓库自带 ONNX 模型时使用真实语义向量，否则退回与旧索引一致的 Hash 维度。"""
    model = MODEL_DIR / "model.onnx"
    tokenizer = MODEL_DIR / "tokenizer.json"
    if model.is_file() and tokenizer.is_file():
        return OnnxEmbedder(model, tokenizer)
    return HashingEmbedder()


def _subject_assets(subject: str) -> tuple[set[str], set[str]]:
    chunks = json.loads((SUBJECTS / subject / "chunks.json").read_text(encoding="utf-8"))
    taxonomy = json.loads((SUBJECTS / subject / "taxonomy.json").read_text(encoding="utf-8"))
    return {chunk["chunk_code"] for chunk in chunks}, {point["code"] for point in taxonomy["points"]}


def _retriever(limit: int = 3) -> MultiSubjectRetriever:
    return MultiSubjectRetriever(subjects_root=SUBJECTS, limit=limit, embedder=_embedder())


def _pipeline(tmp_path, retriever: MultiSubjectRetriever) -> OfflinePipeline:
    return OfflinePipeline(
        index=None,
        embedder=_embedder(),
        llm=LlmClient(mock=True),
        adapter=MockDemoAdapter(),
        data_dir=tmp_path,
        retriever=retriever,
    )


class TestMultiSubjectPipeline:
    @pytest.mark.parametrize("subject", SUBJECT_CODES)
    def test_offline_pipeline_stays_inside_subject(self, tmp_path, subject):
        result = _pipeline(tmp_path, _retriever()).run(
            {"taskNo": f"T-{subject}", "filePath": "missing.jpg", "subject": subject}
        )
        payload = result["result"]
        chunk_codes, kp_codes = _subject_assets(subject)

        assert payload["subject"] == subject
        assert payload["subjectLabel"]
        assert result["status"] == "SUCCEEDED"
        assert result["refused"] == 0
        assert len(payload["questions"]) == 3

        citations = 0
        violations = 0
        for analysis in payload["analyses"]:
            assert analysis["kpCode"] in kp_codes
            assert isinstance(analysis["rootCauseChain"], list)
            for citation in analysis["citations"]:
                for code in citation["chunk_codes"]:
                    citations += 1
                    if code not in chunk_codes:
                        violations += 1
        assert citations > 0
        assert violations == 0
        assert violations / citations == 0.0

        for question in payload["questions"]:
            assert question["kpCodes"]
            assert set(question["kpCodes"]) <= kp_codes

    def test_default_subject_is_math_high(self, tmp_path):
        payload = _pipeline(tmp_path, _retriever()).run({"filePath": "missing.jpg"})["result"]
        assert payload["subject"] == "math_high"
        assert payload["subjectLabel"] == "高中数学"

    def test_prompt_uses_subject_label(self):
        retrievals = _retriever().search("physics_high", "求加速度", top_k=3)
        prompt = build_user_prompt("求加速度", retrievals, "physics_high")
        assert "高中物理" in prompt
        assert retrievals[0].chunk_code in prompt

    def test_lru_keeps_three_shards(self):
        retriever = _retriever(limit=3)
        for subject in ["math_high", "physics_high", "cs_408", "english_high"]:
            assert retriever.search(subject, "函数", top_k=1)

        assert retriever.cached_subjects() == ["physics_high", "cs_408", "english_high"]
        assert retriever.load_count == 4
        assert retriever.limit == 3


class TestSubjectRegistryIntegration:
    def test_every_pack_has_label(self):
        registry = json.loads((SUBJECTS / "registry.json").read_text(encoding="utf-8"))
        codes = {entry["code"] for entry in registry["subjects"]}
        assert codes <= set(SUBJECT_LABELS)
        assert subject_label("science_primary") == "小学科学"

    def test_unknown_subject_label_does_not_fall_back_to_math(self):
        """未知学科码要显示自身，不能静默套用「高中数学」——否则故障提示会误导用户。"""
        assert subject_label("no_such_subject_xyz") == "no_such_subject_xyz"
        assert subject_label("") == "高中数学"
        assert subject_label(None) == "高中数学"

    def test_unknown_subject_uses_its_own_taxonomy_questions(self):
        questions = demo_questions("science_primary")
        assert len(questions) == 3
        assert questions[0].startswith("1.")
        assert "植物" in "".join(questions) or "科学" in "".join(questions)
        assert demo_questions("math_high")[0].startswith("1. 已知函数")

    def test_offline_pipeline_supports_new_k12_subject(self, tmp_path):
        result = _pipeline(tmp_path, _retriever()).run(
            {"taskNo": "T-science-primary", "filePath": "missing.jpg",
             "subject": "science_primary"}
        )
        payload = result["result"]
        assert result["status"] == "SUCCEEDED"
        assert payload["subject"] == "science_primary"
        assert payload["subjectLabel"] == "小学科学"
        assert len(payload["questions"]) == 3
        kp_codes = {point["code"] for point in json.loads(
            (SUBJECTS / "science_primary" / "taxonomy.json").read_text(encoding="utf-8")
        )["points"]}
        for analysis in payload["analyses"]:
            assert analysis["kpCode"] in kp_codes
