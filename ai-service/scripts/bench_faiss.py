"""FAISS 召回延迟压测：200 次只读查询，输出 P50 / P95，验证 < 5ms、理想 < 1ms。"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.embedder import get_embedder  # noqa: E402
from app.rag.index_reader import ChunkIndex, load_chunks  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def percentile(values: list[float], ratio: float) -> float:
    if not values:
        return float("nan")
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * ratio))]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", default=str(PROJECT_ROOT / "data" / "knowledge" / "chunks.json"))
    parser.add_argument("--vectors", default=str(PROJECT_ROOT / "data" / "knowledge" / "index" / "vectors.npy"))
    parser.add_argument("--faiss", default=str(PROJECT_ROOT / "data" / "knowledge" / "index" / "faiss.index"))
    parser.add_argument("--rounds", type=int, default=200)
    args = parser.parse_args()

    chunks = load_chunks(args.chunks)
    embedder = get_embedder()
    index = ChunkIndex.load(args.chunks, args.vectors, embedder)
    faiss_loaded = index.attach_faiss(args.faiss)
    if not faiss_loaded:
        raise SystemExit("FAISS 索引加载失败，请先运行 scripts/build_index.py")

    queries = [chunk.content[:32] for chunk in chunks[: args.rounds]]
    for query in queries[:20]:  # 预热
        index.search(query, top_k=5)

    index_times: list[float] = []
    e2e_times: list[float] = []
    for query in queries:
        vector = embedder.encode([query]).astype(np.float32)
        start = time.perf_counter()
        index._faiss_index.search(vector, 5)  # noqa: SLF001 - 压测直接调用索引
        index_times.append((time.perf_counter() - start) * 1000)

        start = time.perf_counter()
        index.search(query, top_k=5)
        e2e_times.append((time.perf_counter() - start) * 1000)

    print(f"CHUNKS {len(chunks)} ROUNDS {len(queries)} FAISS {faiss_loaded}")
    print(f"INDEX_P50_MS {statistics.median(index_times):.4f} INDEX_P95_MS {percentile(index_times, 0.95):.4f}")
    print(f"E2E_P50_MS {statistics.median(e2e_times):.4f} E2E_P95_MS {percentile(e2e_times, 0.95):.4f}")


if __name__ == "__main__":
    main()
