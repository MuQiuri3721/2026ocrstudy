import json

import numpy as np

from app.rag.bm25 import BM25Index, tokenize
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import Chunk
from app.rag.retriever import MultiSubjectRetriever


class FixedQueryEmbedder:
    """所有查询都编码为 [1, 0]，便于精确控制每个分片的余弦分。"""

    dim = 2

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.tile(np.array([1.0, 0.0], dtype=np.float32), (len(texts), 1))


def _write_shard(root, code: str, rows: list[tuple[str, str, str, list[float]]]) -> None:
    subject_dir = root / code
    (subject_dir / "index").mkdir(parents=True)
    chunks = [
        {"chunk_code": chunk_code, "kp_code": kp_code, "content": content}
        for chunk_code, kp_code, content, _ in rows
    ]
    (subject_dir / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    vectors = np.array([vector for *_, vector in rows], dtype=np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    np.save(subject_dir / "index" / "vectors.npy", vectors)


def _rows(code: str, texts: list[str], vectors: list[list[float]]):
    return [
        (f"{code}-{index}", f"KP-{index}", text, vector)
        for index, (text, vector) in enumerate(zip(texts, vectors))
    ]


def test_tokenize_chinese_bigrams_ascii_and_numbers():
    tokens = tokenize("函数单调性 TCP 三次握手 408")

    assert {"函数", "数单", "单调", "调性", "tcp", "三次", "次握", "握手", "408"} <= set(tokens)
    assert all(len(token) == 1 or token.isascii() or len(token) == 2 for token in tokens)


def test_bm25_ranks_rare_keyword_first():
    chunks = [
        Chunk("A-1", "KP-1", "函数的单调性与导数符号判断"),
        Chunk("A-2", "KP-2", "函数极值与最值的通用求法"),
        Chunk("A-3", "KP-3", "洛必达法则用于未定式极限"),
    ]
    index = BM25Index(chunks)

    results = index.search("洛必达法则", top_k=2)

    assert [item.chunk_code for item in results] == ["A-3"]


def test_hybrid_rescues_rare_keyword_over_vector_rank(tmp_path):
    # A 余弦更高但完全不命中关键词；B 余弦 0.6，BM25 命中后融合分 0.72 > 0.70
    rows = _rows(
        "math_high",
        ["公共概念 基础定义", "ZZZ 稀有术语"],
        [[0.70, 0.71414284], [0.60, 0.80]],
    )
    _write_shard(tmp_path, "math_high", rows)
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, embedder=FixedQueryEmbedder())

    vector_hits = retriever.search("math_high", "ZZZ", top_k=2)
    hybrid_hits = retriever.search("math_high", "ZZZ", top_k=2, hybrid=True)

    assert vector_hits[0].chunk_code == "math_high-0"
    assert hybrid_hits[0].chunk_code == "math_high-1"
    assert hybrid_hits[0].score > vector_hits[0].score


def test_hybrid_scores_preserve_vector_lower_bound(tmp_path):
    texts = [
        "函数单调性判断方法",
        "导数与函数极值",
        "数列求和的错位相减",
        "今天天气很好",
    ]
    rng = np.random.default_rng(7)
    vectors = rng.normal(size=(len(texts), 16)).astype(np.float32).tolist()
    _write_shard(tmp_path, "math_high", _rows("math_high", texts, vectors))
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, embedder=HashingEmbedder(dim=16))
    query = "函数单调性"

    cosine = retriever.get("math_high").score_all(query)
    chunks = retriever.get("math_high").chunks
    cosine_by_code = {
        chunk.chunk_code: float(cosine[index]) for index, chunk in enumerate(chunks)
    }
    results = retriever.search("math_high", query, top_k=4, hybrid=True)

    assert len(results) == 4
    for item in results:
        assert item.score + 1e-6 >= cosine_by_code[item.chunk_code]


def test_hybrid_is_deterministic(tmp_path):
    texts = ["函数单调性判断方法", "导数与函数极值", "数列求和的错位相减"]
    vectors = [[1.0, 0.0], [0.8, 0.6], [0.2, 0.98]]
    _write_shard(tmp_path, "math_high", _rows("math_high", texts, vectors))
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, embedder=FixedQueryEmbedder())

    first = retriever.search("math_high", "函数单调性", top_k=3, hybrid=True)
    second = retriever.search("math_high", "函数单调性", top_k=3, hybrid=True)

    assert [(item.chunk_code, item.score) for item in first] == [
        (item.chunk_code, item.score) for item in second
    ]


def test_hybrid_keeps_subject_isolation(tmp_path):
    _write_shard(
        tmp_path, "math_high",
        _rows("math_high", ["函数单调性"], [[1.0, 0.0]]),
    )
    _write_shard(
        tmp_path, "physics_high",
        _rows("physics_high", ["牛顿第二定律"], [[1.0, 0.0]]),
    )
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, embedder=FixedQueryEmbedder())

    results = retriever.search("physics_high", "函数单调性", top_k=5, hybrid=True)

    assert results
    assert all(item.chunk_code.startswith("physics_high-") for item in results)


def test_lru_caches_hybrid_shards_and_bm25(tmp_path):
    for code, name in [("math_high", "函数"), ("physics_high", "受力"), ("cs_408", "页表")]:
        _write_shard(tmp_path, code, _rows(code, [name], [[1.0, 0.0]]))
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, limit=2, embedder=FixedQueryEmbedder())

    for code in ["math_high", "physics_high", "cs_408"]:
        assert retriever.search(code, "复习", top_k=1, hybrid=True)
    assert retriever.cached_subjects() == ["physics_high", "cs_408"]
    assert retriever.load_count == 3

    retriever.search("cs_408", "页表", top_k=1, hybrid=True)
    assert retriever.load_count == 3


def test_cs408_synonym_expansion_boosts_paraphrased_bm25(tmp_path):
    from app.rag.synonyms import expand_query

    expanded = expand_query("系统发生抖动怎么处理", subject="cs_408")
    assert "页面置换" in expanded and "工作集" in expanded

    _write_shard(
        tmp_path,
        "cs_408",
        _rows(
            "cs_408",
            [
                "TCP 三次握手与连接建立",
                "页面置换算法与工作集缺页率控制",
                "二叉树前序遍历非递归实现",
            ],
            [[0.5, 0.5], [0.5, 0.5], [0.5, 0.5]],
        ),
    )
    retriever = MultiSubjectRetriever(subjects_root=tmp_path, embedder=FixedQueryEmbedder())
    results = retriever.search("cs_408", "系统发生抖动怎么处理", top_k=1, hybrid=True)
    assert results
    assert results[0].chunk_code == "cs_408-1"
