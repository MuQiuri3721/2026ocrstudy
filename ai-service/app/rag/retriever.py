"""多学科分片检索：按 subject 懒加载分片索引，LRU 限制常驻分片数量。"""
from __future__ import annotations

import json
import threading
from collections import OrderedDict
from pathlib import Path

import numpy as np

from app.core.config import settings
from app.rag.embedder import Embedder, get_embedder
from app.rag.index_reader import ChunkIndex, RetrievedChunk, load_chunks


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
        self._cache: OrderedDict[str, ChunkIndex] = OrderedDict()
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

    def _load(self, subject: str) -> ChunkIndex:
        subject_dir = self._root / subject
        chunks_path = subject_dir / "chunks.json"
        vectors_path = subject_dir / "index" / "vectors.npy"
        index_path = subject_dir / "index" / "faiss.index"
        if not chunks_path.exists() or not vectors_path.exists():
            raise ValueError(f"学科分片不存在或未构建索引: {subject}")
        chunks = load_chunks(chunks_path)
        vectors = np.load(vectors_path).astype(np.float32)
        index = ChunkIndex(chunks, vectors, self._embedder)
        if index_path.exists():
            index.attach_faiss(index_path)
        self._load_count += 1
        return index

    def get(self, subject: str | None) -> ChunkIndex:
        code = (subject or "math_high").strip() or "math_high"
        with self._lock:
            if code in self._cache:
                self._cache.move_to_end(code)
                return self._cache[code]
            index = self._load(code)
            self._cache[code] = index
            while len(self._cache) > self._limit:
                self._cache.popitem(last=False)
            return index

    def search(self, subject: str | None, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        return self.get(subject).search(query, top_k=top_k)


_RETRIEVER: MultiSubjectRetriever | None = None


def get_multi_subject_retriever() -> MultiSubjectRetriever:
    global _RETRIEVER
    if _RETRIEVER is None:
        _RETRIEVER = MultiSubjectRetriever()
    return _RETRIEVER
