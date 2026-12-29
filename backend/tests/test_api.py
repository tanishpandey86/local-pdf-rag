import json

import pymupdf
import pytest
from app import generate, index, ingest, retrieve
from app.main import app, settings
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    settings.pdf_dir.mkdir()
    settings.chroma_dir.mkdir()
    monkeypatch.setattr(ingest, "_client", None)
    monkeypatch.setattr(
        ingest, "embed_documents", lambda texts: [[1.0, 0.0] for _ in texts]
    )
    monkeypatch.setattr(retrieve, "embed_query", lambda text: [1.0, 0.0])
    index.invalidate()
    with TestClient(app) as c:
        yield c
    index.invalidate()


def pdf(n=1):
    with pymupdf.open() as doc:
        for i in range(n):
            doc.new_page().insert_text(
                (50, 50), f"Heron visited eighteen research sites on day {i + 1}."
            )
        return doc.tobytes()


def test_lifecycle(client):
    files = {"file": ("sample.pdf", pdf())}
    response = client.post("/upload", files=files)
    assert response.status_code == 200, response.text
    doc = response.json()["doc_id"]
    assert client.post("/upload", files=files).status_code == 422
    query = {"query": "Heron", "mode": "bm25", "doc_id": doc}
    source = client.post("/search", json=query).json()["results"][0]
    assert source["distance"] is None and source["score"] > 0
    page = f"/documents/{doc}/pages/1/0"
    assert client.get(page).content.startswith(b"\x89PNG")
    assert client.delete("/documents/" + doc).is_success
    assert not list(settings.pdf_dir.iterdir())
    assert client.get(page).status_code == 404
    assert not client.post("/search", json=query).json()["results"]


def test_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0)
    assert (
        client.post("/upload", files={"file": ("large.pdf", pdf())}).status_code == 413
    )
    assert not list(settings.pdf_dir.iterdir())


def test_summary_and_stream(client, monkeypatch):
    assert client.post("/upload", files={"file": ("long.pdf", pdf(17))}).is_success
    prompts = []

    def chat(prompt, system):
        prompts.append(prompt)
        return "Heron [1]"

    monkeypatch.setattr(generate, "_chat", chat)
    assert client.post("/ask", json={"question": "summarize"}).is_success
    assert any("day 17" in p for p in prompts)
    monkeypatch.setattr(generate, "tokens", lambda p: iter(["Heron", " [1]"]))
    lines = client.post("/ask/stream", json={"question": "Heron"}).text.splitlines()
    assert json.loads(lines[0])["delta"] == "Heron"
    assert json.loads(lines[-1])["answer"] == "Heron [1]"


def test_semantic(monkeypatch):
    monkeypatch.setattr(settings, "semantic_chunks", True)
    monkeypatch.setattr(ingest, "embed_documents", lambda x: [[1.0, 0.0], [0.0, 1.0]])
    assert len(ingest.page_chunks("word " * 42 + "ends. Here is a new subject.")) == 2


def test_comparison(client, monkeypatch):
    for name, n in [("first.pdf", 1), ("second.pdf", 2)]:
        assert client.post("/upload", files={"file": (name, pdf(n))}).is_success
    monkeypatch.setattr(generate, "_chat", lambda *args: "Compare [1] and [2]")
    answer = client.post("/ask", json={"question": "Compare both documents"}).json()
    assert len({s["file"] for s in answer["sources"][:2]}) == 2


def test_reranking(client, monkeypatch):
    assert client.post("/upload", files={"file": ("two.pdf", pdf(2))}).is_success

    class MockModel:
        def rerank(self, query, texts):
            return [float("day 2" in text) for text in texts]

    monkeypatch.setattr(retrieve, "reranker", MockModel)
    results = client.post("/search", json={"query": "Heron", "mode": "rerank"}).json()[
        "results"
    ]
    assert results[0]["page"] == 2


def test_ocr_fallback(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "ocr", True)

    class Page:
        def get_text(self, mode=None, textpage=None):
            return textpage or ""

        def get_textpage_ocr(self, **kwargs):
            return "Scanned words"

    from contextlib import nullcontext

    class Document(list):
        is_pdf = True
        needs_pass = False

    monkeypatch.setattr(pymupdf, "open", lambda path: nullcontext(Document([Page()])))
    assert ingest.extract_pages(tmp_path / "scan.pdf") == [(1, "Scanned words")]
