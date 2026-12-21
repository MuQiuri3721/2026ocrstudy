import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBJECTS_ROOT = ROOT / "data" / "knowledge" / "subjects"
sys.path.insert(0, str(ROOT / "ai-service"))

from app.rag.embedder import get_embedder  # noqa: E402
from app.rag.index_reader import ChunkIndex, load_chunks  # noqa: E402

DEMO_CODES = {
    "math_high",
    "math_junior",
    "physics_high",
    "chemistry_high",
    "english_high",
    "chinese_high",
    "cs_408",
}

EXPECTED_COUNTS = {
    "math_high": 271,
    "math_junior": 315,
    "physics_high": 177,
    "chemistry_high": 102,
    "english_high": 259,
    "chinese_high": 144,
}


def load_registry() -> dict:
    return json.loads((SUBJECTS_ROOT / "registry.json").read_text(encoding="utf-8"))


def test_every_registered_subject_has_a_working_isolated_index():
    from app.rag.retriever import MultiSubjectRetriever

    retriever = MultiSubjectRetriever(subjects_root=SUBJECTS_ROOT, embedder=get_embedder())
    for entry in load_registry()["subjects"]:
        code = entry["code"]
        taxonomy = json.loads((SUBJECTS_ROOT / code / "taxonomy.json").read_text(encoding="utf-8"))
        query = taxonomy["points"][0]["name"]
        hits = retriever.search(code, query, top_k=3)
        codes = {chunk.chunk_code for chunk in load_chunks(SUBJECTS_ROOT / code / "chunks.json")}
        assert hits, code
        assert all(hit.chunk_code in codes for hit in hits), code
        assert len(retriever.cached_subjects()) <= 3


def test_registry_contains_seven_complete_packs():
    registry = load_registry()
    entries = {entry["code"]: entry for entry in registry["subjects"]}

    assert DEMO_CODES.issubset(entries)
    for code in DEMO_CODES:
        entry = entries[code]
        assert entry["kpCount"] > 0
        assert entry["edgeCount"] >= 0
        assert entry["sourceLicense"]
        assert (SUBJECTS_ROOT / code / "taxonomy.json").exists()
        assert (SUBJECTS_ROOT / code / "chunks.json").exists()
        assert (SUBJECTS_ROOT / code / "index" / "faiss.index").exists()
        assert entry["p95Ms"] < 50.0  # 端到端检索含 bge ONNX 在线编码
        assert entry["chunkCount"] > entry["kpCount"]


def test_k12_subject_counts_match_source():
    entries = {entry["code"]: entry for entry in load_registry()["subjects"]}
    for code, expected in EXPECTED_COUNTS.items():
        assert entries[code]["kpCount"] == expected


def test_physics_index_is_isolated_from_other_subjects():
    physics_chunks = load_chunks(SUBJECTS_ROOT / "physics_high" / "chunks.json")
    physics_kps = {chunk.kp_code for chunk in physics_chunks}
    for chunk in physics_chunks:
        assert chunk.chunk_code.startswith("PHYSICS_HIGH-")
        assert "english" not in chunk.chunk_code.lower()

    index = ChunkIndex.load(
        SUBJECTS_ROOT / "physics_high" / "chunks.json",
        SUBJECTS_ROOT / "physics_high" / "index" / "vectors.npy",
        get_embedder(),
    )
    assert index.attach_faiss(SUBJECTS_ROOT / "physics_high" / "index" / "faiss.index")
    results = index.search("牛顿第二定律 加速度与力", top_k=10)

    assert results
    assert all(result.kp_code in physics_kps for result in results)
    assert not any("TCP" in result.content or "英语" in result.content for result in results)


def test_math_high_cross_stage_prerequisites_load():
    math_high = json.loads(
        (SUBJECTS_ROOT / "math_high" / "taxonomy.json").read_text(encoding="utf-8")
    )
    math_junior = json.loads(
        (SUBJECTS_ROOT / "math_junior" / "taxonomy.json").read_text(encoding="utf-8")
    )
    junior_codes = {point["code"] for point in math_junior["points"]}
    cross_edges = [
        edge
        for point in math_high["points"]
        for edge in point.get("cross_stage_prerequisites", [])
    ]

    assert cross_edges
    assert all(edge["subject_code"] == "math_junior" for edge in cross_edges)
    assert all(edge["kp_code"] in junior_codes for edge in cross_edges)


def test_cs408_has_enough_points_cross_edges_and_card_types():
    taxonomy = json.loads(
        (SUBJECTS_ROOT / "cs_408" / "taxonomy.json").read_text(encoding="utf-8")
    )
    points = taxonomy["points"]
    codes = {point["code"] for point in points}

    assert len(points) >= 80
    assert {point["module"] for point in points} == {
        "数据结构", "计算机组成原理", "操作系统", "计算机网络"
    }
    cross_edges = [
        (point["code"], prerequisite)
        for point in points
        for prerequisite in point["prerequisites"]
        if prerequisite.split("-")[1] != point["code"].split("-")[1]
    ]
    assert len(cross_edges) >= 3
    assert ("CS408-OS-011", "CS408-CO-014") in cross_edges
    assert any(prerequisite == "CS408-DS-005" for _, prerequisite in cross_edges)
    assert all(prerequisite in codes for _, prerequisite in cross_edges)

    tcp = next(point for point in points if point["code"] == "CS408-NET-012")
    assert "CS408-NET-024" in tcp["prerequisites"]
    assert "CS408-DS-005" in tcp["prerequisites"]

    raw_chunks = json.loads(
        (SUBJECTS_ROOT / "cs_408" / "chunks.json").read_text(encoding="utf-8")
    )
    first_cards = [chunk for chunk in raw_chunks if chunk["kp_code"] == points[0]["code"]]
    assert {"definition", "method", "pitfall", "example"}.issubset(
        {chunk["type"] for chunk in first_cards}
    )
