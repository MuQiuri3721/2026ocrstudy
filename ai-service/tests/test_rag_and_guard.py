import json
from pathlib import Path

import numpy as np

from app.llm.client import LlmClient
from app.llm.guard import analyze_with_guard, cosine_similarity, run_guard
from app.pipelines.ocr_adapter import MockDemoAdapter
from app.pipelines.orchestrator import OfflinePipeline
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import ChunkIndex, load_chunks
from app.rag.prerequisite import apply_observation, trace_root_causes

DATA = Path(__file__).resolve().parents[2] / "data" / "knowledge"


def build_index() -> ChunkIndex:
    return ChunkIndex.load(DATA / "chunks.json", embedder=HashingEmbedder())


class TestTaxonomy:
    def test_full_high_school_math_coverage(self):
        data = json.loads((DATA / "math_taxonomy.json").read_text(encoding="utf-8"))
        points = data["points"]
        modules = {point["module"] for point in points}
        codes = {point["code"] for point in points}

        assert len(points) == 271
        assert len(modules) >= 4
        for point in points:
            assert 0.5 <= point["exam_weight"] <= 1.5
            for prerequisite in point["prerequisites"]:
                assert prerequisite in codes, f"悬空先修边: {prerequisite}"

    def test_prerequisite_graph_is_acyclic(self):
        points = json.loads((DATA / "math_taxonomy.json").read_text(encoding="utf-8"))["points"]
        graph = {point["code"]: point["prerequisites"] for point in points}
        white, gray, black = 0, 1, 2
        color = {code: white for code in graph}

        def visit(node: str) -> bool:
            color[node] = gray
            for prerequisite in graph.get(node, []):
                if prerequisite not in color:
                    continue
                if color[prerequisite] == gray:
                    return True
                if color[prerequisite] == white and visit(prerequisite):
                    return True
            color[node] = black
            return False

        assert not any(color[code] == white and visit(code) for code in list(graph))


class TestCards:
    def test_coverage_uniqueness_and_types(self):
        points = json.loads((DATA / "math_taxonomy.json").read_text(encoding="utf-8"))["points"]
        chunks = json.loads((DATA / "chunks.json").read_text(encoding="utf-8"))

        codes = [chunk["chunk_code"] for chunk in chunks]
        assert len(codes) == len(set(codes)), "chunk_code 必须唯一"
        assert len(chunks) >= 1250

        covered = {chunk["kp_code"] for chunk in chunks}
        assert {point["code"] for point in points} <= covered, "存在无卡片覆盖的知识点"

        types = {chunk["type"] for chunk in chunks}
        assert {"definition", "method", "pitfall", "example"} <= types


class TestEmbedder:
    def test_deterministic(self):
        embedder = HashingEmbedder()
        first = embedder.encode(["函数单调性"])
        second = HashingEmbedder().encode(["函数单调性"])
        assert np.array_equal(first, second)

    def test_similar_texts_score_higher(self):
        embedder = HashingEmbedder()
        similar = cosine_similarity("函数的单调性", "函数单调性", embedder)
        unrelated = cosine_similarity("函数的单调性", "今天天气很好", embedder)
        assert similar > unrelated


class TestIndex:
    def test_search_returns_matching_knowledge_point(self):
        index = build_index()
        results = index.search("判断函数单调性", top_k=3)
        assert results
        assert all(result.score > 0 for result in results)
        codes = {
            point["code"]
            for point in json.loads((DATA / "math_taxonomy.json").read_text(encoding="utf-8"))["points"]
        }
        assert results[0].kp_code in codes

    def test_recall_hit_rate(self):
        index = build_index()
        chunks = load_chunks(DATA / "chunks.json")[:100]
        hits = 0
        for chunk in chunks:
            results = index.search(chunk.content, top_k=1)
            if results and results[0].chunk_code == chunk.chunk_code:
                hits += 1
        assert hits / len(chunks) >= 0.95


class TestMastery:
    def test_reproducible(self):
        first = apply_observation("HS-M-FUNC-002", [(1.0, 1.0), (1.2, 0.0)], None, 0.0)
        second = apply_observation("HS-M-FUNC-002", [(1.0, 1.0), (1.2, 0.0)], None, 0.0)
        assert first == second
        assert first.evidence_status == "sufficient"

    def test_insufficient_evidence(self):
        update = apply_observation("HS-M-FUNC-002", [(1.0, 1.0)], None, 0.0)
        assert update.evidence_status == "insufficient"

    def test_bfs_trace(self):
        mastery = {"A": 0.4, "B": 0.5, "C": 0.3}
        prerequisites = {"A": ["B"], "B": ["C"], "C": []}
        assert [item["code"] for item in trace_root_causes("A", mastery, prerequisites)] == ["C", "B"]


class FakeLlm:
    def __init__(self, payload_factory):
        self.calls = 0
        self._factory = payload_factory

    def analyze(self, stem, retrievals, retry_errors=None):
        self.calls += 1
        return self._factory(retrievals)


class TestGuard:
    def _retrievals(self):
        return build_index().search("函数单调性", top_k=3)

    def test_fabricated_chunk_id_is_refused(self):
        def payload_factory(retrievals):
            return {
                "analysis": [{"claim_id": "c1", "text": "编造引用"}],
                "citations": [{"claim_id": "c1", "chunk_codes": ["CHK-9999"]}],
            }

        llm = FakeLlm(payload_factory)
        outcome = analyze_with_guard(llm, HashingEmbedder(), "题目", self._retrievals())

        assert outcome.is_refused is True
        assert outcome.attempts == 2
        assert any("CHK-9999" in error for error in outcome.errors)

    def test_weak_support_is_refused(self):
        def payload_factory(retrievals):
            return {
                "analysis": [{"claim_id": "c1", "text": "今天天气很好适合出门散步"}],
                "citations": [{"claim_id": "c1", "chunk_codes": [retrievals[0].chunk_code]}],
            }

        outcome = analyze_with_guard(FakeLlm(payload_factory), HashingEmbedder(), "题目", self._retrievals())

        assert outcome.is_refused is True
        assert outcome.reason == "support"

    def test_supported_output_passes(self):
        def payload_factory(retrievals):
            return {
                "analysis": [{"claim_id": "c1", "text": retrievals[0].content}],
                "citations": [{"claim_id": "c1", "chunk_codes": [retrievals[0].chunk_code]}],
            }

        outcome = analyze_with_guard(FakeLlm(payload_factory), HashingEmbedder(), "题目", self._retrievals())

        assert outcome.passed is True
        assert outcome.is_refused is False
        assert outcome.attempts == 1

    def test_low_retrieval_refuses_without_llm_call(self):
        llm = FakeLlm(lambda retrievals: {"analysis": [], "citations": []})
        low = self._retrievals()[:1]
        low = [type(low[0])(low[0].chunk_code, low[0].kp_code, low[0].content, 0.01)]

        outcome = analyze_with_guard(llm, HashingEmbedder(), "题目", low)

        assert outcome.is_refused is True
        assert outcome.reason == "low_retrieval"
        assert llm.calls == 0


class TestOrchestrator:
    def test_offline_pipeline_runs_without_api_key(self, tmp_path):
        pipeline = OfflinePipeline(
            index=build_index(),
            embedder=HashingEmbedder(),
            llm=LlmClient(mock=True),
            adapter=MockDemoAdapter(),
            data_dir=tmp_path,
        )
        stages = []

        result = pipeline.run({"taskNo": "T-1", "filePath": "missing.jpg"}, lambda s, p: stages.append(s))

        assert len(result["questions"]) == 3
        assert result["refused"] == 0
        assert result["status"] == "SUCCEEDED"
        assert all(item["kp_code"] for item in result["analyses"])
        assert all(len(item["payload"]["variants"]) == 3 for item in result["analyses"])
        assert "PARSING" in stages and "RETRIEVING" in stages
