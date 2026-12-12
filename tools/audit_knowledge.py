"""知识库一致性审计：registry / taxonomy / chunks / FAISS 索引四者对账。

用法（在 ai-service 目录）：
    .\\.venv\\Scripts\\python.exe ..\\tools\\audit_knowledge.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Cypress\2026ocrstudy\ocrstudy")
KNOW = ROOT / "data" / "knowledge"
sys.path.insert(0, str(ROOT / "ai-service"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    reg_path = KNOW / "registry.json"
    subjects_root = KNOW / "subjects"
    if reg_path.exists():
        registry = load_json(reg_path)
        subjects = registry.get("subjects", [])
        print(f"registry subjects: {len(subjects)}")
    else:
        print("registry.json 不存在 → 按目录枚举（retriever 也是这个回退逻辑）")
        subjects = [
            {"key": d.name, "meta": {}}
            for d in sorted(subjects_root.iterdir())
            if d.is_dir()
        ]
        print(f"subjects dirs: {len(subjects)}")

    problems: list[str] = []
    total_points = total_chunks = total_vectors = 0

    for entry in subjects:
        key = entry.get("key") or entry.get("subject") or entry.get("id")
        meta = entry.get("meta", {}) or {}
        base = KNOW / "subjects" / key

        tax_path = base / "taxonomy.json"
        chunks_path = base / "chunks.json"
        index_dir = base / "index"
        vectors = index_dir / "vectors.npy"
        faiss_idx = index_dir / "faiss.index"
        bench = index_dir / "bench.json"

        if not tax_path.exists():
            problems.append(f"{key}: taxonomy.json 缺失")
            continue
        tax = load_json(tax_path)
        points = tax.get("points", [])
        codes = {p.get("code") for p in points}

        chunk_count = 0
        chunk_kps: set[str] = set()
        if chunks_path.exists():
            chunks = load_json(chunks_path)
            if isinstance(chunks, dict):
                chunks = chunks.get("chunks", [])
            chunk_count = len(chunks)
            chunk_kps = {c.get("kp_code") for c in chunks if c.get("kp_code")}
        else:
            problems.append(f"{key}: chunks.json 缺失")

        vec_rows = 0
        if vectors.exists():
            try:
                import numpy as np

                vec_rows = int(np.load(vectors, mmap_mode="r").shape[0])
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{key}: vectors.npy 读取失败 {exc}")
        else:
            problems.append(f"{key}: vectors.npy 缺失")

        index_vectors = 0
        if not faiss_idx.exists():
            problems.append(f"{key}: faiss.index 缺失")
        else:
            try:
                import faiss

                index_vectors = int(faiss.read_index(str(faiss_idx)).ntotal)
            except Exception as exc:  # noqa: BLE001
                index_vectors = -1
                problems.append(f"{key}: faiss 读取失败 {exc}")

        if chunk_count != vec_rows:
            problems.append(f"{key}: chunks={chunk_count} != vectors={vec_rows}")
        if index_vectors != vec_rows:
            problems.append(f"{key}: faiss.ntotal={index_vectors} != vectors={vec_rows}")
        orphan = chunk_kps - codes
        if orphan:
            problems.append(f"{key}: {len(orphan)} 个卡片指向不存在的知识点 例:{sorted(orphan)[:3]}")
        no_card = codes - chunk_kps
        if len(no_card) > len(codes) * 0.5:
            problems.append(f"{key}: {len(no_card)}/{len(codes)} 个知识点没有卡片")

        registered = meta.get("pointCount") or meta.get("points")
        if registered and registered != len(points):
            problems.append(f"{key}: registry 记录 {registered} 点 != 实际 {len(points)}")

        total_points += len(points)
        total_chunks += chunk_count
        total_vectors += vec_rows

    print(f"taxonomy 知识点总计: {total_points}")
    print(f"chunks 卡片总计: {total_chunks}")
    print(f"vectors 行总计: {total_vectors}")
    print(f"索引一致性: {'一致' if total_chunks == total_vectors else '不一致'}")
    print(f"问题数: {len(problems)}")
    for p in problems:
        print("  -", p)
    # 目录里有但 registry 没登记
    on_disk = {d.name for d in (KNOW / "subjects").iterdir() if d.is_dir()}
    missing = on_disk - {e.get("key") or e.get("subject") for e in subjects}
    if missing:
        print("未登记在 registry 的学科目录:", sorted(missing))


if __name__ == "__main__":
    main()
