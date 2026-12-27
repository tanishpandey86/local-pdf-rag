import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.generate import strip_thinking
from app.ingest import chunk_text, clean_text


def test_chunks_respect_size():
    text = "\n\n".join(" ".join(f"w{i}" for i in range(80)) for _ in range(10))
    chunks = chunk_text(text, chunk_words=200, overlap_words=20)
    assert len(chunks) > 1
    assert all(len(c.split()) <= 260 for c in chunks)


def test_long_paragraph_is_split():
    text = " ".join(f"w{i}" for i in range(1000))
    assert len(chunk_text(text, 300, 30)) >= 3


def test_clean_text_joins_hyphenation():
    assert "information" in clean_text("infor-\nmation")


def test_strip_thinking():
    assert strip_thinking("<think>hmm</think>Answer") == "Answer"
