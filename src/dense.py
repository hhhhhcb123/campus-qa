# -*- coding: utf-8 -*-
"""本地向量检索（dense retrieval）：fastembed + BAAI/bge-small-zh-v1.5（512 维）。

- 第一次运行会下载模型（约 90MB）；已下载时会直接读缓存 fastembed_cache/。
- 文档向量存到 data/processed/dense_bge_small_zh.npy（可删除，会自动重建）。
"""
from __future__ import annotations

import os

import numpy as np

from .config import PROCESSED_DIR, ROOT

MODEL_NAME = "BAAI/bge-small-zh-v1.5"
CACHE_DIR = ROOT / "fastembed_cache"
EMB_PATH = PROCESSED_DIR / "dense_bge_small_zh.npy"


def _embedder():
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=MODEL_NAME, cache_dir=str(CACHE_DIR))


def embed_documents(texts: list[str]) -> np.ndarray:
    v = np.array(list(_embedder().passage_embed(texts)), dtype="float32")
    v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-12
    return v


BGE_QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："


def embed_query(query: str) -> np.ndarray:
    # BGE 中文 v1.5 官方推荐：query 前加一句指令；实测 hit@1 7/19 → 9/19
    v = np.array(list(_embedder().embed([BGE_QUERY_PREFIX + query])), dtype="float32")[0]
    v /= np.linalg.norm(v) + 1e-12
    return v


def build_or_load_dense(chunks: list[dict]) -> np.ndarray:
    if EMB_PATH.exists():
        arr = np.load(EMB_PATH)
        if arr.shape[0] == len(chunks):
            return arr
    arr = embed_documents([c["text"] for c in chunks])
    np.save(EMB_PATH, arr)
    return arr


class DenseIndex:
    def __init__(self, chunks: list[dict], embeddings: np.ndarray | None = None):
        self.chunks = chunks
        self.emb = build_or_load_dense(chunks) if embeddings is None else embeddings

    def search(self, query: str, k: int = 5) -> list[tuple[float, dict]]:
        q = embed_query(query)
        scores = self.emb @ q
        idx = np.argsort(-scores)[:k]
        return [(float(scores[i]), self.chunks[int(i)]) for i in idx]
