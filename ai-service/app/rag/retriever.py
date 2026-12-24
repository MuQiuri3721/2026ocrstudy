"""多学科分片检索：按 subject 懒加载分片索引，LRU 限制常驻分片数量，支持向量 + BM25 混合重排。"""
from __future__ import annotations

import json
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.rag.bm25 import BM25Index
from app.rag.embedder import Embedder, get_embedder
from app.rag.index_reader import ChunkIndex, RetrievedChunk, load_chunks
from app.rag.synonyms import expand_query

HYBRID_ALPHA = 0.7
"""向量余弦权重；BM25 归一化后占 0.3，且融合分不低于余弦分以保持 0.20 召回阈值语义。"""


@dataclass
class _Shard:
    index: ChunkIndex
    bm25: BM25Index | None = None


def default_subjects_root() -> Path:
    candidate = Path(settings.data_dir) / "knowledge" / "subjects"
    if candidate.exists():
        return candidate
    return Path(__file__).resolve().parents[3] / "data" / "knowledge" / "subjects"


class MultiSubjectRetriever:
    """最多缓存 3 个学科分片，超出后按 LRU 淘汰，控制常驻内存。"""

    def __init__(self, subjects_root: Path | None = None, limit: int = 3,
                 embedder: Embedder | None = None) -> None:
        self._root = subjects_root or default_subjects_root()
        self._limit = max(1, limit)
        self._embedder = embedder or get_embedder()
        self._cache: OrderedDict[str, _Shard] = OrderedDict()
        self._lock = threading.RLock()
        self._load_count = 0

    @property
    def limit(self) -> int:
        return self._limit

    @property
    def load_count(self) -> int:
        return self._load_count

    def cached_subjects(self) -> list[str]:
        with self._lock:
            return list(self._cache.keys())

    def available_subjects(self) -> list[str]:
        registry = self._root / "registry.json"
        if registry.exists():
            data = json.loads(registry.read_text(encoding="utf-8"))
            return [item["code"] for item in data.get("subjects", [])]
        return sorted(
            child.name for child in self._root.iterdir()
            if (child / "chunks.json").exists()
        )

    def _load(self, subject: str) -> _Shard:
        subject_dir = self._root / subject
        chunks_path = subject_dir / "chunks.json"
        vectors_path = subject_dir / "index" / "vectors.npy"
        index_path = subject_dir / "index" / "faiss.index"
        if not chunks_path.exists() or not vectors_path.exists():
            raise ValueError(f"学科分片不存在或未构建索引: {subject}")
        chunks = load_chunks(chunks_path)
        vectors = np.load(vectors_path).astype(np.float32)
        if vectors.ndim != 2 or vectors.shape[1] != self._embedder.dim:
            actual = vectors.shape[1] if vectors.ndim == 2 else vectors.shape
            raise ValueError(
                f"学科 {subject} 向量维度 {actual} 与当前嵌入器 "
                f"{type(self._embedder).__name__}(dim={self._embedder.dim}) 不一致；"
                "请使用同一嵌入模型重新运行 build_index.py --multi-subject"
            )
        if vectors.shape[0] != len(chunks):
            raise ValueError(
                f"学科 {subject} 向量条数 {vectors.shape[0]} 与 chunks 条数 {len(chunks)} 不一致"
            )
        index = ChunkIndex(chunks, vectors, self._embedder)
        if index_path.exists():
            index.attach_faiss(index_path)
        self._load_count += 1
        return _Shard(index=index)

    def _get_shard(self, subject: str | None) -> _Shard:
        code = (subject or "math_high").strip() or "math_high"
        with self._lock:
            if code in self._cache:
                self._cache.move_to_end(code)
                return self._cache[code]
            shard = self._load(code)
            self._cache[code] = shard
            while len(self._cache) > self._limit:
                self._cache.popitem(last=False)
            return shard

    def get(self, subject: str | None) -> ChunkIndex:
        return self._get_shard(subject).index

    def _bm25_for(self, shard: _Shard) -> BM25Index:
        with self._lock:
            if shard.bm25 is None:
                shard.bm25 = BM25Index(shard.index.chunks)
            return shard.bm25

    def search(self, subject: str | None, query: str, top_k: int = 5,
               hybrid: bool = False) -> list[RetrievedChunk]:
        shard = self._get_shard(subject)
        if not hybrid:
            return shard.index.search(query, top_k=top_k)
        return self._hybrid_search(shard, query, top_k=top_k, subject=subject)

    def _hybrid_search(self, shard: _Shard, query: str, top_k: int,
                       subject: str | None = None) -> list[RetrievedChunk]:
        """向量余弦 + 归一化 BM25 融合；融合分取 max(余弦, 0.7·余弦 + 0.3·BM25)，不破坏 0.20 阈值。"""
        count = len(shard.index)
        if count == 0:
            return []
        cosine = shard.index.score_all(query)
        bm25 = self._bm25_for(shard).scores(expand_query(query, subject=subject))
        max_bm25 = float(bm25.max()) if bm25.size else 0.0
        if max_bm25 > 0:
            normalized = bm25 / max_bm25
            fused = np.maximum(cosine, HYBRID_ALPHA * cosine + (1 - HYBRID_ALPHA) * normalized)
        else:
            fused = cosine
        k = min(max(top_k, 1), count)
        order = np.argsort(-fused, kind="stable")[:k]
        results: list[RetrievedChunk] = []
        for position in order:
            chunk = shard.index.chunks[int(position)]
            results.append(
                RetrievedChunk(
                    chunk.chunk_code,
                    chunk.kp_code,
                    chunk.content,
                    float(fused[int(position)]),
                )
            )
        return results


_RETRIEVER: MultiSubjectRetriever | None = None


def get_multi_subject_retriever() -> MultiSubjectRetriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = MultiSubjectRetriever()
    return _RETRIEVER
