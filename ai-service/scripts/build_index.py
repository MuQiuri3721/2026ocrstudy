"""离线构建知识卡片索引：优先输出 FAISS IndexFlatIP，同时保存 NumPy 向量。"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.embedder import get_embedder  # noqa: E402
from app.rag.index_reader import ChunkIndex, load_chunks  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"


def build_faiss(vectors: np.ndarray, out_dir: Path) -> bool:
    try:
        import faiss

        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        with tempfile.NamedTemporaryFile(suffix=".index", delete=False) as handle:
            temp_path = Path(handle.name)
        faiss.write_index(index, str(temp_path))
        shutil.move(str(temp_path), str(out_dir / "faiss.index"))
        return True
    except Exception as exc:  # faiss 不可用时仍保留 NumPy 向量
        print(f"WARN: faiss unavailable ({exc}), fallback to numpy vectors")
        return False


def percentile(values: list[float], ratio: float) -> float:
    ordered = sorted(values)
    position = max(0, min(len(ordered) - 1, int(round(ratio * (len(ordered) - 1)))))
    return ordered[position]


def benchmark(index: ChunkIndex, queries: list[str], rounds: int = 200) -> tuple[float, float]:
    latencies = []
    for index_no in range(rounds):
        query = queries[index_no % len(queries)]
        started = time.perf_counter()
        index.search(query, top_k=5)
        latencies.append((time.perf_counter() - started) * 1000)
    return round(statistics.mean(latencies), 4), round(percentile(latencies, 0.95), 4)


def build_multi_subject(subject_filter: str = "") -> None:
    registry_path = SUBJECTS_ROOT / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    embedder = get_embedder()
    print(f"EMBEDDER {type(embedder).__name__} dim={embedder.dim}")
    targets = [
        item for item in registry["subjects"]
        if not subject_filter or item["code"] == subject_filter
    ]
    if not targets:
        raise SystemExit(f"未找到学科分片: {subject_filter}")
    for subject in targets:
        code = subject["code"]
        chunks_path = SUBJECTS_ROOT / code / "chunks.json"
        if not chunks_path.exists():
            raise SystemExit(f"缺少分片卡片：{chunks_path}，请先运行 generate_cards.py --multi-subject")
        chunks = load_chunks(chunks_path)
        vectors = embedder.encode([chunk.content for chunk in chunks]).astype(np.float32)
        out_dir = SUBJECTS_ROOT / code / "index"
        out_dir.mkdir(parents=True, exist_ok=True)
        np.save(out_dir / "vectors.npy", vectors)
        faiss_ready = build_faiss(vectors, out_dir)

        index = ChunkIndex.load(chunks_path, out_dir / "vectors.npy", embedder)
        if faiss_ready:
            index.attach_faiss(out_dir / "faiss.index")
        queries = [chunk.content for chunk in chunks[:20]] or ["知识点"]
        p50, p95 = benchmark(index, queries)
        size = (out_dir / "faiss.index").stat().st_size if faiss_ready else (out_dir / "vectors.npy").stat().st_size
        subject.update(
            {
                "chunkCount": len(chunks),
                "vectorDim": int(vectors.shape[1]),
                "p50Ms": p50,
                "p95Ms": p95,
                "indexBytes": size,
                "faissReady": faiss_ready,
            }
        )
        (out_dir / "bench.json").write_text(
            json.dumps(
                {
                    "subject": code,
                    "chunks": len(chunks),
                    "dim": int(vectors.shape[1]),
                    "rounds": 200,
                    "p50Ms": p50,
                    "p95Ms": p95,
                    "indexBytes": size,
                    "faiss": faiss_ready,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        print(
            f"BUILT {code} chunks={len(chunks)} dim={vectors.shape[1]} faiss={faiss_ready} "
            f"p50={p50}ms p95={p95}ms size={size}B"
        )
        if p95 >= 50.0:
            raise SystemExit(f"{code} P95={p95}ms 超过 50ms 验收线（含 ONNX 在线编码）")
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", default=str(PROJECT_ROOT / "data" / "knowledge" / "chunks.json"))
    parser.add_argument("--out", default=str(PROJECT_ROOT / "data" / "knowledge" / "index"))
    parser.add_argument("--multi-subject", action="store_true", help="按 registry 构建各学科分片索引")
    parser.add_argument("--subject", default="", help="仅构建指定学科分片（配合 --multi-subject）")
    args = parser.parse_args()

    if args.multi_subject:
        build_multi_subject(args.subject)
        return

    chunks = load_chunks(args.chunks)
    embedder = get_embedder()
    print(f"EMBEDDER {type(embedder).__name__} dim={embedder.dim}")
    vectors = embedder.encode([chunk.content for chunk in chunks]).astype(np.float32)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "vectors.npy", vectors)
    faiss_ready = build_faiss(vectors, out_dir)

    print(f"BUILT chunks={len(chunks)} dim={vectors.shape[1]} faiss={faiss_ready} out={out_dir}")


if __name__ == "__main__":
    main()
