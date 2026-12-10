"""Hypothesis 属性测试：确定性、值域边界与解析鲁棒性。"""
import json
import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.llm.citation_guard import Claim, validate_citations
from app.llm.client import _parse_llm_json
from app.rag.bm25 import BM25Index
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import Chunk
from app.rag.prerequisite import apply_observation

PROPERTY_SETTINGS = settings(max_examples=50, deadline=None)


@PROPERTY_SETTINGS
@given(texts=st.lists(st.text(max_size=30), max_size=5))
def test_hashing_embedder_is_deterministic_and_normalized(texts):
    embedder = HashingEmbedder(dim=64)
    first = embedder.encode(texts)
    second = HashingEmbedder(dim=64).encode(texts)

    np.testing.assert_array_equal(first, second)
    assert first.shape == (len(texts), 64)
    norms = np.linalg.norm(first, axis=1)
    assert np.all(norms <= 1.0 + 1e-6)
    for text, norm in zip(texts, norms):
        if text.strip():
            assert norm == pytest.approx(1.0, abs=1e-5)
        else:
            assert norm == 0.0


@PROPERTY_SETTINGS
@given(
    items=st.lists(
        st.tuples(st.floats(0.1, 2.0), st.floats(0.0, 1.0)),
        max_size=6,
    ),
    previous=st.none() | st.floats(0.0, 1.0),
    previous_evidence=st.floats(0.0, 5.0),
)
def test_mastery_update_stays_in_unit_interval_and_is_reproducible(items, previous, previous_evidence):
    first = apply_observation("KP-1", items, previous, previous_evidence)
    second = apply_observation("KP-1", items, previous, previous_evidence)

    assert first == second
    assert 0.0 <= first.score <= 1.0
    assert 0.0 <= first.mastery_after <= 1.0
    expected_total = sum(weight for weight, _ in items) + previous_evidence
    assert first.evidence_status == ("sufficient" if expected_total >= 2.0 else "insufficient")


@PROPERTY_SETTINGS
@given(
    allowed=st.frozensets(
        st.text(min_size=1, max_size=6).filter(lambda value: "__fabricated__" not in value),
        min_size=1,
        max_size=4,
    ),
    claim_ids=st.lists(st.text(min_size=1, max_size=6), min_size=1, max_size=4, unique=True),
)
def test_citation_validation_closes_on_allowed_codes(allowed, claim_ids):
    claims = [Claim(claim_id, f"结论-{index}") for index, claim_id in enumerate(claim_ids)]
    codes = sorted(allowed)
    citations = [
        {"claim_id": claim_id, "chunk_codes": [codes[index % len(codes)]]}
        for index, claim_id in enumerate(claim_ids)
    ]
    assert validate_citations(claims, citations, allowed) == []

    assert validate_citations(claims, [], allowed)

    fabricated = [dict(item) for item in citations]
    fabricated[0]["chunk_codes"] = ["__fabricated__"]
    assert validate_citations(claims, fabricated, allowed)


@PROPERTY_SETTINGS
@given(
    texts=st.lists(st.text(max_size=40), min_size=1, max_size=6),
    query=st.text(max_size=20),
    top_k=st.integers(min_value=1, max_value=10),
)
def test_bm25_scores_are_finite_and_top_k_is_bounded(texts, query, top_k):
    chunks = [Chunk(f"C-{index}", f"K-{index}", text) for index, text in enumerate(texts)]
    index = BM25Index(chunks)

    scores = index.scores(query)
    results = index.search(query, top_k=top_k)

    assert scores.shape == (len(chunks),)
    assert np.all(np.isfinite(scores))
    assert len(results) <= min(top_k, len(chunks))
    assert all(math.isfinite(item.score) and item.score >= 0 for item in results)


JSON_SCALARS = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=10)
)
JSON_VALUES = st.recursive(
    JSON_SCALARS,
    lambda children: st.lists(children, max_size=3)
    | st.dictionaries(st.text(max_size=8), children, max_size=3),
    max_leaves=10,
)


@PROPERTY_SETTINGS
@given(payload=st.dictionaries(st.text(max_size=8), JSON_VALUES, max_size=3))
def test_parse_llm_json_round_trips_valid_json(payload):
    dumped = json.dumps(payload, ensure_ascii=False)

    assert _parse_llm_json(dumped) == payload
    assert _parse_llm_json(f"```json\n{dumped}\n```") == payload
    assert _parse_llm_json(f"模型说明：{dumped} 以上是结果") == payload
