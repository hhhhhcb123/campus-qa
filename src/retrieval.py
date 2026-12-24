# -*- coding: utf-8 -*-
"""BM25 稀疏检索（纯 Python，无第三方依赖）。

中文用「单字 + 二元组」切词；英文/数字按字母数字串切。
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter

from .config import CHUNKS_PATH

CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
ALNUM_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    text = text.lower()
    toks = ALNUM_RE.findall(text)
    for seg in CJK_RE.findall(text):
        toks.extend(list(seg))  # 单字
        toks.extend(seg[i : i + 2] for i in range(len(seg) - 1))  # 二元组
    return toks


class BM25Index:
    def __init__(self, docs: list[dict], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs = docs
        self.tfs = [Counter(tokenize(d["text"])) for d in docs]
        self.lens = [sum(tf.values()) for tf in self.tfs]
        self.avgdl = sum(self.lens) / max(1, len(self.lens))
        df: Counter = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 5) -> list[tuple[float, dict]]:
        q = tokenize(query)
        scores: list[tuple[float, int]] = []
        for i, tf in enumerate(self.tfs):
            s = 0.0
            dl = self.lens[i]
            for t in q:
                f = tf.get(t, 0)
                if not f:
                    continue
                s += (
                    self.idf.get(t, 0.0)
                    * f
                    * (self.k1 + 1)
                    / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
                )
            if s > 0:
                scores.append((s, i))
        scores.sort(reverse=True)
        return [(s, self.docs[i]) for s, i in scores[:k]]


def load_chunks(path=CHUNKS_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_index(chunks: list[dict] | None = None) -> BM25Index:
    return BM25Index(chunks if chunks is not None else load_chunks())
