"""Retrieval hit-rate: is the expected page inside the top-k results?
Usage: python eval/run_eval.py [--k 5]   (backend must be running)"""
import argparse
import json
from pathlib import Path

import httpx

API = "http://localhost:8000"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    args = ap.parse_args()

    questions = json.loads((Path(__file__).parent / "questions.json").read_text())
    hits = 0
    for q in questions:
        r = httpx.post(f"{API}/search", json={"query": q["question"], "k": args.k}, timeout=120)
        r.raise_for_status()
        found = any(
            s["file"] == q["expected_file"] and s["page"] == q["expected_page"]
            for s in r.json()["results"]
        )
        hits += found
        print(("HIT  " if found else "MISS ") + q["question"])
    print(f"\nHit rate @ {args.k}: {hits}/{len(questions)} = {hits / len(questions):.0%}")


if __name__ == "__main__":
    main()
