# -*- coding: utf-8 -*-
"""延大校园事务问答 · Streamlit 界面。

运行（在 campus-qa 目录下）：
    .venv/Scripts/streamlit.exe run app.py
"""
import os

import streamlit as st

# 部署到 Streamlit Cloud 等平台时：key 放到平台的 Secrets 里，这里读进环境变量（本地仍走 .env）
for _k in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL"):
    if not os.getenv(_k):
        try:
            _v = st.secrets.get(_k)
        except Exception:
            _v = None
        if _v:
            os.environ[_k] = str(_v)

from src.rag import RAG

st.set_page_config(page_title="延大校园事务问答 Demo", page_icon="🎓", layout="wide")
st.title("🎓 延大校园事务问答 · RAG Demo")
st.caption("语料来自延安大学官网公开文件；回答仅供参考，请以学校最新官方发布为准。")


@st.cache_resource
def get_rag(mode: str):
    return RAG(top_k=5, mode=mode)


with st.sidebar:
    st.markdown("### 检索方式")
    mode = st.radio(
        "选一种检索方式",
        ["bm25", "dense", "hybrid"],
        format_func=lambda m: {"bm25": "BM25（关键词）", "dense": "向量（BGE-small-zh）", "hybrid": "混合（RRF）"}[m],
        label_visibility="collapsed",
    )

try:
    rag = get_rag(mode)
except Exception as e:  # 还没 ingest
    st.error(f"加载失败：{e}\n\n先运行 `python -m src.ingest`。")
    st.stop()

with st.form("ask"):
    q = st.text_input("输入你的问题", placeholder="例如：转专业需要满足什么条件？")
    go = st.form_submit_button("提问")

if go and q.strip():
    hits = rag.retrieve(q, k=5)

    if not hits:
        st.warning("没有检索到相关片段。")
    else:
        with st.spinner("生成回答中…"):
            try:
                answer, _ = rag.answer(q)
                st.markdown("### 回答")
                st.markdown(answer)
            except Exception as e:
                st.error(f"生成失败：{e}")
                st.info("没有配置 API key 时，也可以先看下面的检索片段。")

        st.markdown("### 检索到的片段（Top-5）")
        for i, (score, d) in enumerate(hits, 1):
            meta = d["source"] + (f" · 第 {d['page']} 页" if d.get("page") else "")
            with st.expander(f"[{i}] {meta} · 相关度 {score:.3f}"):
                st.write(d["text"])
