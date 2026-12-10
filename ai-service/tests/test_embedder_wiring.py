import json
from pathlib import Path

import numpy as np
import pytest

from app.core.config import settings
from app.rag.embedder import HashingEmbedder, OnnxEmbedder, get_embedder
from app.rag.retriever import MultiSubjectRetriever


def _write_shard(root, code: str, texts: list[str], dim: int) -> None:
    subject_dir = root / code
    (subject_dir / "index").mkdir(parents=True)
    chunks = [
        {"chunk_code": f"{code}-{index}", "kp_code": f"KP-{index}", "content": text}
        for index, text in enumerate(texts)
    ]
    (subject_dir / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    rng = np.random.default_rng(2026)
    vectors = rng.normal(size=(len(texts), dim)).astype(np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    np.save(subject_dir / "index" / "vectors.npy", vectors)


class TestEmbedderFactory:
    def test_unconfigured_paths_auto_discover_bundled_model(self, monkeypatch):
        monkeypatch.setattr(settings, "embedding_model_path", "")
        monkeypatch.setattr(settings, "embedding_tokenizer_path", "")
        embedder = get_embedder()
        model_dir = Path(__file__).resolve().parents[1] / "models" / "bge-small-zh-v1.5"
        if (model_dir / "model.onnx").is_file() and (model_dir / "tokenizer.json").is_file():
            assert isinstance(embedder, OnnxEmbedder)
            assert embedder.dim == 512
        else:
            assert isinstance(embedder, HashingEmbedder)
            assert embedder.dim == 2048

    def test_missing_files_fall_back_to_hashing(self, tmp_path):
        embedder = get_embedder(tmp_path / "missing.onnx", tmp_path / "missing-tokenizer.json")
        assert isinstance(embedder, HashingEmbedder)

    def test_settings_paths_are_read_by_factory(self, tmp_path, monkeypatch):
        model = tmp_path / "model.onnx"
        tokenizer = tmp_path / "tokenizer.json"
        model.write_bytes(b"not-a-real-onnx")
        tokenizer.write_text("{}", encoding="utf-8")
        monkeypatch.setattr(settings, "embedding_model_path", str(model))
        monkeypatch.setattr(settings, "embedding_tokenizer_path", str(tokenizer))

        embedder = get_embedder()

        # 损坏/缺失 onnxruntime+tokenizers 时工厂必须安全降级，而不是让服务启动失败
        assert isinstance(embedder, HashingEmbedder)


class TestDimensionGuard:
    def test_rejects_shard_dimension_mismatch(self, tmp_path):
        _write_shard(tmp_path, "math_high", ["函数单调性", "导数与极值"], dim=16)
        retriever = MultiSubjectRetriever(
            subjects_root=tmp_path, embedder=HashingEmbedder(dim=32)
        )

        with pytest.raises(ValueError, match="向量维度"):
            retriever.search("math_high", "函数", top_k=1)

    def test_accepts_matching_shard_dimension(self, tmp_path):
        _write_shard(tmp_path, "math_high", ["函数单调性", "导数与极值"], dim=32)
        retriever = MultiSubjectRetriever(
            subjects_root=tmp_path, embedder=HashingEmbedder(dim=32)
        )

        results = retriever.search("math_high", "函数单调性", top_k=2)

        assert results
        assert all(result.chunk_code.startswith("math_high-") for result in results)
