# -*- coding: utf-8 -*-
"""三种检索方式对比：BM25 / Dense(BGE-small-zh) / Hybrid(RRF)。

用法（项目根目录）：
    python -m src.compare_retrieval
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from .config import EVAL_PATH
from .retrieval import build_index, load_chunks

RRF_K = 60


def hit(hits, ev, k):
    return any(any(e in h[1]["text"] for e in ev) for h in hits[:k])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(EVAL_PATH), help="评测集 CSV 路径")
    args = ap.parse_args()
    ev_path = Path(args.csv)

    chunks = load_chunks()
    rows = list(csv.DictReader(ev_path.open(encoding="utf-8-sig")))
    bm25 = build_index(chunks)
    print("building dense index ...")
    from .dense import DenseIndex

    dense = DenseIndex(chunks)
    byid = {c["id"]: c for c in chunks}
    modes = ["bm25", "dense", "hybrid"]
    ks = (1, 3, 5)
    count = {m: {k: 0 for k in ks} for m in modes}
    n = 0
    detail = []

    for r in rows:
        if r.get("answerable", "1").strip() == "0":
            continue
        ev = [x.strip() for x in r.get("evidence", "").split("|") if x.strip()]
        if not ev:
            continue
        n += 1
        q = r["question"]
        b = bm25.search(q, 10)
        d = dense.search(q, 10)
        rr: dict[str, float] = {}
        for rank, (_, c) in enumerate(b, 1):
            rr[c["id"]] = rr.get(c["id"], 0.0) + 1.0 / (RRF_K + rank)
        for rank, (_, c) in enumerate(d, 1):
            rr[c["id"]] = rr.get(c["id"], 0.0) + 1.0 / (RRF_K + rank)
        hy = [(sc, byid[i]) for i, sc in sorted(rr.items(), key=lambda kv: -kv[1])][:10]

        line = [r.get("id", ""), q[:60]]
        for m, hits in (("bm25", b), ("dense", d), ("hybrid", hy)):
            for k in ks:
                if hit(hits, ev, k):
                    count[m][k] += 1
            line.append(f"{hits[0][1]['id'][-12:] if hits else ''}")
        detail.append(line)

    print(f"\n===== 检索对比（{n} 道可回答题） =====")
    print(f"{'方式':<8} {'Hit@1':>10} {'Hit@3':>10} {'Hit@5':>10}")
    for m in modes:
        cells = " ".join(f"{count[m][k]}/{n} ({count[m][k]/n:.1%})" for k in ks)
        print(f"{m:<8} {cells}")

    out = ev_path.with_name(f"retrieval_comparison_{ev_path.stem}.txt")
    with out.open("w", encoding="utf-8") as f:
        f.write(f"n={n}\n")
        for m in modes:
            f.write(f"{m} " + " ".join(f"Hit@{k}={count[m][k]}/{n}" for k in ks) + "\n")
    print("written:", out)


if __name__ == "__main__":
    main()
