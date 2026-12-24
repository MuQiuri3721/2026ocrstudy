from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.rag.embedder import Embedder, get_embedder


@dataclass(frozen=True)
class Chunk:
    chunk_code: str
    kp_code: str
    content: str


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_code: str
    kp_code: str
    content: str
    score: float


def load_chunks(path: str | Path) -> list[Chunk]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Chunk(item["chunk_code"], item["kp_code"], item["content"]) for item in raw]


class ChunkIndex:
    """只读知识卡片索引：优先 FAISS IndexFlatIP，缺少 faiss 时退化为 NumPy 余弦检索。"""

    def __init__(self, chunks: list[Chunk], vectors: np.ndarray, embedder: Embedder) -> None:
        self._chunks = chunks
        self._vectors = vectors.astype(np.float32)
        self._embedder = embedder
        self._faiss_index = None

    def __len__(self) -> int:
        return len(self._chunks)

    @property
    def chunks(self) -> list[Chunk]:
        return self._chunks

    @classmethod
    def build(cls, chunks: list[Chunk], embedder: Embedder | None = None) -> "ChunkIndex":
        embedder = embedder or get_embedder()
        vectors = embedder.encode([chunk.content for chunk in chunks])
        return cls(chunks, vectors, embedder)

    @classmethod
    def load(cls, chunks_path: str | Path, vectors_path: str | Path | None = None,
             embedder: Embedder | None = None) -> "ChunkIndex":
        embedder = embedder or get_embedder()
        chunks = load_chunks(chunks_path)
        if vectors_path and Path(vectors_path).exists():
            vectors = np.load(vectors_path)
        else:
            vectors = embedder.encode([chunk.content for chunk in chunks])
        return cls(chunks, vectors, embedder)

    def attach_faiss(self, index_path: str | Path) -> bool:
        try:
            import faiss

            # faiss 的 C++ 读取器在 Windows 下不识别含中文的路径，改为读字节后反序列化
            raw = np.frombuffer(Path(index_path).read_bytes(), dtype=np.uint8)
            faiss_index = faiss.deserialize_index(raw)
            expected_dim = self._vectors.shape[1] if self._vectors.ndim == 2 else self._embedder.dim
            if getattr(faiss_index, "d", -1) != expected_dim or getattr(faiss_index, "ntotal", -1) != len(self._chunks):
                self._faiss_index = None
                return False
            self._faiss_index = faiss_index
            # FAISS 已持有全量向量，释放同名 NumPy 副本，避免双份常驻内存
            dim = self._vectors.shape[1] if self._vectors.ndim == 2 else 0
            self._vectors = np.zeros((0, dim), dtype=np.float32)
            return True
        except Exception:
            self._faiss_index = None
            return False

    def _encode_query(self, query: str) -> np.ndarray:
        encoder = getattr(self._embedder, "encode_query", None)
        if encoder is not None:
            return encoder([query]).astype(np.float32)
        return self._embedder.encode([query]).astype(np.float32)

    def score_all(self, query: str) -> np.ndarray:
        """返回与 chunks 下标对齐的全量余弦分，供混合检索做融合重排。"""
        if not self._chunks:
            return np.zeros(0, dtype=np.float32)
        query_vector = self._encode_query(query)
        if self._faiss_index is not None:
            total = min(len(self._chunks), int(getattr(self._faiss_index, "ntotal", len(self._chunks))))
            if total <= 0:
                return np.zeros(len(self._chunks), dtype=np.float32)
            scores, indices = self._faiss_index.search(query_vector, total)
            result = np.zeros(len(self._chunks), dtype=np.float32)
            for index, score in zip(indices[0].tolist(), scores[0].tolist()):
                if 0 <= index < len(self._chunks):
                    result[index] = score
            return result
        return (self._vectors @ query_vector[0]).astype(np.float32)

    def search(self, query: str, top_k: int = 20) -> list[RetrievedChunk]:
        if not self._chunks:
            return []
        query_vector = self._encode_query(query)
        k = min(max(int(top_k), 1), len(self._chunks))

        if self._faiss_index is not None:
            scores, indices = self._faiss_index.search(query_vector, k)
            pairs = list(zip(indices[0].tolist(), scores[0].tolist()))
        else:
            scores = self._vectors @ query_vector[0]
            order = np.argsort(-scores)[:k]
            pairs = [(int(index), float(scores[index])) for index in order]

        results: list[RetrievedChunk] = []
        for index, score in pairs:
            if index < 0 or index >= len(self._chunks):
                continue
            chunk = self._chunks[index]
            results.append(RetrievedChunk(chunk.chunk_code, chunk.kp_code, chunk.content, float(score)))
        return results
