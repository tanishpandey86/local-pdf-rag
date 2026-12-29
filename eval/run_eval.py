"""Run in an isolated temporary store with local Ollama embeddings."""

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))


def build(folder):
    for name, pages in json.loads((ROOT / "corpus.json").read_text()).items():
        with pymupdf.open() as pdf:
            for text in pages:
                page = pdf.new_page(width=520, height=350)
                page.insert_textbox(
                    (35, 40, 485, 320), text, fontsize=17, lineheight=1.6
                )
            pdf.save(folder / name)
        yield folder / name


def measure(search, questions, k, mode):
    durations = []
    hits = []
    rr = []
    coverage = []
    for case in questions:
        gold = set(case["pages"])
        if not gold:
            continue
        start = time.perf_counter()
        sources = search(case.get("standalone", case["question"]), k=k, mode=mode)
        durations.append(time.perf_counter() - start)
        pages = [f"{s.file}:{s.page}" for s in sources]
        ranks = [i for i, p in enumerate(pages, 1) if p in gold]
        hits.append(bool(ranks))
        rr.append(1 / min(ranks) if ranks else 0)
        coverage.append(gold.issubset(pages))
    print(
        f"{mode} n={len(rr)} hit@{k}={statistics.mean(hits):.3f} MRR@{k}={statistics.mean(rr):.3f} all-pages={statistics.mean(coverage):.3f} median={statistics.median(durations) * 1000:.1f}ms",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--modes", nargs="+", default=["bm25", "vector", "hybrid"])
    args = parser.parse_args()
    questions = json.loads((ROOT / "questions.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(
            DATA_DIR=tmp,
            EMBED_PROVIDER="ollama",
            OLLAMA_URL="http://localhost:11434",
            OLLAMA_EMBED_MODEL="embeddinggemma",
        )
        from app import ingest, retrieve

        for path in build(Path(tmp)):
            ingest.ingest_pdf(path, path.name)
        for mode in args.modes:
            measure(retrieve.search, questions, args.k, mode)


if __name__ == "__main__":
    main()
