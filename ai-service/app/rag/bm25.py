"""纯 Python BM25：中文二元组 + ASCII 单词/数字，确定性打分，无第三方依赖。"""
from __future__ import annotations

import math
import re
from array import array
from collections import Counter

import numpy as np

from app.rag.index_reader import Chunk, RetrievedChunk

_TOKEN_PATTERN = re.compile(r"[A-Za-z]+|\d+(?:\.\d+)?|[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """中文连续片段切二元组（单字保留），英文按单词、数字按整数/小数切分并小写化。"""
    tokens: list[str] = []
    for match in _TOKEN_PATTERN.finditer(text or ""):
        piece = match.group()
        if "\u4e00" <= piece[0] <= "\u9fff":
            if len(piece) == 1:
                tokens.append(piece)
            else:
                tokens.extend(piece[index:index + 2] for index in range(len(piece) - 1))
        else:
            tokens.append(piece.lower())
    return tokens


class BM25Index:
    """倒排表使用 `array('i')` 压缩存储（doc_id, tf 交替），控制常驻内存。"""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self._chunks = chunks
        self._k1 = k1
        self._b = b
        doc_lengths = array("i")
        postings: dict[str, array] = {}
        for doc_id, chunk in enumerate(chunks):
            tokens = tokenize(chunk.content)
            doc_lengths.append(len(tokens))
            for term, tf in Counter(tokens).items():
                posting = postings.get(term)
                if posting is None:
                    posting = array("i")
                    postings[term] = posting
                posting.append(doc_id)
                posting.append(tf)
        self._doc_lengths = np.frombuffer(doc_lengths, dtype=np.int32).copy()
        # 每个 term 一个扁平 int32 数组 [doc_id, tf, doc_id, tf, ...]，便于向量化累加
        self._postings = {
            term: np.frombuffer(posting, dtype=np.int32).copy()
            for term, posting in postings.items()
        }
        total = int(self._doc_lengths.sum())
        self._avgdl = total / len(doc_lengths) if doc_lengths else 0.0
        count = len(chunks)
        self._idf = {
            term: math.log(1 + (count - len(posting) // 2 + 0.5) / (len(posting) // 2 + 0.5))
            for term, posting in postings.items()
        }

    def __len__(self) -> int:
        return len(self._chunks)

    def scores(self, query: str) -> np.ndarray:
        result = np.zeros(len(self._chunks), dtype=np.float32)
        if not self._chunks:
            return result
        for term in sorted(set(tokenize(query))):
            posting = self._postings.get(term)
            if posting is None:
                continue
            doc_ids = posting[0::2]
            term_freq = posting[1::2].astype(np.float32)
            length_ratio = self._doc_lengths[doc_ids] / self._avgdl if self._avgdl > 0 else 0.0
            denominator = term_freq + self._k1 * (1 - self._b + self._b * length_ratio)
            result[doc_ids] += self._idf[term] * term_freq * (self._k1 + 1) / denominator
        return result

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        if not self._chunks:
            return []
        scores = self.scores(query)
        k = min(max(top_k, 1), len(self._chunks))
        order = np.argsort(-scores, kind="stable")[:k]
        results: list[RetrievedChunk] = []
        for index in order:
            score = float(scores[int(index)])
            if score <= 0:
                continue
            chunk = self._chunks[int(index)]
            results.append(RetrievedChunk(chunk.chunk_code, chunk.kp_code, chunk.content, score))
        return results
