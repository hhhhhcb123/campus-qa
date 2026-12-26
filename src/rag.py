# -*- coding: utf-8 -*-
"""检索 + 拼 prompt + 调 DeepSeek 生成答案。"""
from __future__ import annotations

import requests

from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
from .retrieval import build_index, load_chunks

SYSTEM_PROMPT = """你是延安大学校园事务问答助手。你只能依据用户提供的【资料】回答。

规则：
1) 先给结论，再给依据；
2) 每条依据在句末标注编号（如 [1]），并写明出自哪份文件；
3) 资料里没有的内容，只回答「资料中未提及」，不要编造；
4) 日期、金额、比例、条文编号必须与资料原文一致；
5) 如果资料有明显日期（如通知），提醒用户以学校最新官方发布为准。"""


def make_context(hits: list[tuple[float, dict]]) -> str:
    lines = []
    for i, (score, d) in enumerate(hits, 1):
        meta = d.get("source", "")
        if d.get("page"):
            meta += f"，第 {d['page']} 页"
        lines.append(f"[{i}]（来源：{meta}）\n{d['text']}")
    return "\n\n".join(lines)


def call_llm(messages: list[dict], temperature: float = 0.2) -> str:
    if not LLM_API_KEY:
        raise RuntimeError(
            "没有配置 DEEPSEEK_API_KEY：复制 .env.example 为 .env 并填写你的 key。"
        )
    resp = requests.post(
        f"{LLM_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {LLM_API_KEY}", "Content-Type": "application/json"},
        json={"model": LLM_MODEL, "messages": messages, "temperature": temperature},
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


class RAG:
    def __init__(self, top_k: int = 5, mode: str = "bm25"):
        """mode: bm25（关键词）| dense（BGE 向量）| hybrid（RRF 混合）"""
        self.chunks = load_chunks()
        self.index = build_index(self.chunks)
        self.top_k = top_k
        self.mode = mode
        self._dense = None

    def _dense_index(self):
        if self._dense is None:
            from .dense import DenseIndex

            self._dense = DenseIndex(self.chunks)
        return self._dense

    def retrieve(self, question: str, k: int | None = None) -> list[tuple[float, dict]]:
        k = k or self.top_k
        if self.mode == "dense":
            return self._dense_index().search(question, k)
        if self.mode == "hybrid":
            from .compare_retrieval import RRF_K

            rr: dict[str, float] = {}
            for hits in (self.index.search(question, max(k, 10)), self._dense_index().search(question, max(k, 10))):
                for rank, (_, c) in enumerate(hits, 1):
                    rr[c["id"]] = rr.get(c["id"], 0.0) + 1.0 / (RRF_K + rank)
            byid = {c["id"]: c for c in self.chunks}
            return [(score, byid[i]) for i, score in sorted(rr.items(), key=lambda kv: -kv[1])][:k]
        return self.index.search(question, k)

    def build_messages(self, question: str, k: int | None = None):
        hits = self.retrieve(question, k)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"【资料】\n{make_context(hits)}\n\n【问题】\n{question}",
            },
        ]
        return messages, hits

    def answer(self, question: str, k: int | None = None) -> tuple[str, list[tuple[float, dict]]]:
        messages, hits = self.build_messages(question, k)
        return call_llm(messages), hits
