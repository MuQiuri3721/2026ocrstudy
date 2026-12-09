"""离线构建知识卡片索引：优先输出 FAISS IndexFlatIP，同时保存 NumPy 向量。"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.embedder import get_embedder  # noqa: E402
from app.rag.index_reader import load_chunks  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--chunks", default=str(PROJECT_ROOT / "data" / "knowledge" / "chunks.json"))
    parser.add_argument("--out", default=str(PROJECT_ROOT / "data" / "knowledge" / "index"))
    args = parser.parse_args()

    chunks = load_chunks(args.chunks)
    embedder = get_embedder()
    vectors = embedder.encode([chunk.content for chunk in chunks]).astype(np.float32)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "vectors.npy", vectors)

    faiss_ready = False
    try:
        import faiss

        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        # faiss 的 C++ 写入器在 Windows 下不识别含中文的路径，先写临时目录再移动
        with tempfile.NamedTemporaryFile(suffix=".index", delete=False) as handle:
            temp_path = Path(handle.name)
        faiss.write_index(index, str(temp_path))
        shutil.move(str(temp_path), str(out_dir / "faiss.index"))
        faiss_ready = True
    except Exception as exc:  # faiss 不可用时仍保留 NumPy 向量
        print(f"WARN: faiss unavailable ({exc}), fallback to numpy vectors")

    print(f"BUILT chunks={len(chunks)} dim={vectors.shape[1]} faiss={faiss_ready} out={out_dir}")


if __name__ == "__main__":
    main()
