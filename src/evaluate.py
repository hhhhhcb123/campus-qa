# -*- coding: utf-8 -*-
"""检索评测：命中率 Hit@k + 漏检清单。

用法（项目根目录）：
    python -m src.evaluate
    python -m src.evaluate --llm        # 同时调用 LLM 生成答案，写进结果 csv

评测集 CSV 列：id, question, answerable, gold_answer, evidence, source_hint
- evidence 用 | 分隔，多个关键词任一出现在 top-k 片段里即算检索命中
- answerable=0 表示「资料里没有」的题，不参与检索命中统计
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .config import EVAL_PATH
from .retrieval import build_index, load_chunks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(EVAL_PATH))
    ap.add_argument("--llm", action="store_true", help="同时调用 LLM 生成答案（需要 .env 里的 key）")
    args = ap.parse_args()

    rows = list(csv.DictReader(Path(args.csv).open(encoding="utf-8-sig")))
    idx = build_index(load_chunks())
    rager = None
    if args.llm:
        from .rag import RAG

        rager = RAG(top_k=5)

    ks = (1, 3, 5)
    hit = {k: 0 for k in ks}
    n_answerable = 0
    out = []

    for r in rows:
        q = r["question"].strip()
        ans = r.get("answerable", "1").strip()
        ev = [x.strip() for x in r.get("evidence", "").split("|") if x.strip()]
        hits = idx.search(q, k=5)
        h = {k: any(any(e in hits[i][1]["text"] for i in range(min(k, len(hits)))) for e in ev) if ev else None
             for k in ks}
        answer = ""
        if rager is not None:
            answer, _ = rager.answer(q)
        rec = {
            "id": r.get("id", ""),
            "question": q,
            "answerable": ans,
            "hit@1": h[1],
            "hit@3": h[3],
            "hit@5": h[5],
            "top1_source": hits[0][1]["source"] if hits else "",
            "top1_id": hits[0][1]["id"] if hits else "",
            "answer": answer,
            "gold_answer": r.get("gold_answer", ""),
        }
        out.append(rec)

        if ans != "0" and ev:
            n_answerable += 1
            for k in ks:
                if h[k]:
                    hit[k] += 1
        mark = "✓" if h[3] else "✗"
        print(f"[{mark}] {r.get('id','')} {q}  → top1={rec['top1_source']}")

    print("\n===== 检索评测 =====")
    print(f"可回答题数：{n_answerable}")
    for k in ks:
        print(f"Hit@{k}: {hit[k]}/{n_answerable} = {hit[k]/max(1,n_answerable):.1%}")

    out_path = Path(args.csv).with_name("results_retrieval.csv")
    fields = list(out[0].keys()) if out else []
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)
    print(f"明细已写入：{out_path}")


if __name__ == "__main__":
    main()
