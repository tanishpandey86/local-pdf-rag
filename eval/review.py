"""Collect local answers for human claim-level faithfulness review."""

import argparse
import json
import os
import tempfile
import time
from pathlib import Path

from run_eval import ROOT, build


def collect(path):
    with tempfile.TemporaryDirectory() as tmp, path.open("x") as out:
        os.environ.update(
            DATA_DIR=tmp,
            EMBED_PROVIDER="ollama",
            LLM_PROVIDER="ollama",
            OLLAMA_URL="http://localhost:11434",
        )
        from app.main import AskRequest, ask, ingest

        for pdf in build(Path(tmp)):
            ingest.ingest_pdf(pdf, pdf.name)
        for case in json.loads((ROOT / "questions.json").read_text()):
            start = time.perf_counter()
            result = ask(
                AskRequest(question=case["question"], history=case.get("history", []))
            )
            row = dict(
                case,
                response=result.model_dump(),
                seconds=time.perf_counter() - start,
                claims=None,
                supported=None,
            )
            print(json.dumps(row), file=out, flush=True)


def score(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if not rows or any(
        type(r["claims"]) != int
        or type(r["supported"]) != int
        or not 0 <= r["supported"] <= r["claims"]
        for r in rows
    ):
        raise ValueError("Rate every row with integer claims and supported counts")
    total = sum(r["claims"] for r in rows)
    if not total:
        raise ValueError("No factual claims rated")
    print("Claim faithfulness", sum(r["supported"] for r in rows) / total)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["collect", "score"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    (collect if args.action == "collect" else score)(args.path)
