# -*- coding: utf-8 -*-
"""把 data/raw 里的 PDF / HTML 抽成文本，切成 chunk，写入 data/processed/chunks.json。

用法（在项目根目录）：
    python -m src.ingest
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from .config import CHUNKS_PATH, PROCESSED_DIR, RAW_DIR

CHUNK_SIZE = 450
CHUNK_OVERLAP = 80
MIN_CHUNK = 30

CONTENT_SELECTORS = [
    "div.v_news_content",
    "div#vsb_content",
    "div.art-body",
    "div.ny-right",
    "article",
    "div.content",
    "div#content",
]


def _clean_line(line: str) -> str:
    line = line.replace("\u3000", " ").replace("\xa0", " ")
    # PDF 抽出来的中文常带空格：把汉字之间的空白删掉
    line = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", line)
    line = re.sub(r"[ \t]+", " ", line)
    return line.strip()


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_clean_line(x) for x in text.split("\n")]
    return "\n".join(x for x in lines if x)


def paragraphs(text: str) -> list[str]:
    """按句末标点把断行合并成段。"""
    out: list[str] = []
    buf = ""
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        buf += ln
        if ln.endswith(("。", "！", "？", "；", "!", "?", "”")):
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return out


def chunk_paragraphs(paras: list[str], size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    chunks: list[str] = []
    cur = ""
    for p in paras:
        if len(p) > size * 2:  # 超长段落直接硬切
            if cur:
                chunks.append(cur)
                cur = ""
            for i in range(0, len(p), size):
                chunks.append(p[i : i + size])
            continue
        if len(cur) + len(p) <= size:
            cur += p
        else:
            if cur:
                chunks.append(cur)
            cur = cur[-overlap:] + p if cur else p
    if cur:
        chunks.append(cur)
    return [c.strip() for c in chunks if len(c.strip()) >= MIN_CHUNK]


def pdf_pages(path: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages, 1):
        pages.append((i, page.extract_text() or ""))
    return pages


def html_text(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(raw, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else path.stem

    node = None
    for sel in CONTENT_SELECTORS:
        cand = soup.select_one(sel)
        if cand is not None and len(cand.get_text(strip=True)) > 200:
            node = cand
            break
    if node is None:  # 兜底：找文本最多的块
        best, best_len = None, 0
        for el in soup.find_all(["div", "section", "article"]):
            n = len(el.get_text(strip=True))
            if n > best_len:
                best, best_len = el, n
        node = best or soup
    return title, clean_text(node.get_text("\n", strip=True))


def main() -> None:
    files = sorted(RAW_DIR.glob("*.pdf")) + sorted(RAW_DIR.glob("*.html"))
    chunks: list[dict] = []

    for f in files:
        if f.suffix.lower() == ".pdf":
            for page_no, raw in pdf_pages(f):
                text = clean_text(raw)
                if not text.strip():
                    continue
                for j, c in enumerate(chunk_paragraphs(paragraphs(text))):
                    chunks.append(
                        {
                            "id": f"{f.stem}__p{page_no:02d}_{j:03d}",
                            "source": f.name,
                            "page": page_no,
                            "text": c,
                        }
                    )
        else:
            title, text = html_text(f)
            for j, c in enumerate(chunk_paragraphs(paragraphs(text))):
                chunks.append(
                    {
                        "id": f"{f.stem}__{j:03d}",
                        "source": f.name,
                        "title": title,
                        "page": None,
                        "text": c,
                    }
                )

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_PATH.write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"files: {len(files)}  chunks: {len(chunks)}")
    lens = [len(c["text"]) for c in chunks]
    if lens:
        print(f"chunk chars: min {min(lens)}  avg {sum(lens)/len(lens):.0f}  max {max(lens)}")
    for f in files:
        n = sum(1 for c in chunks if c["source"] == f.name)
        print(f"  {n:3d}  {f.name}")


if __name__ == "__main__":
    main()
