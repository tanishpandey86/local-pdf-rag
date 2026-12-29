"""PDF -> text -> chunks -> embeddings -> Chroma."""

import hashlib
import re
from pathlib import Path

import chromadb
import numpy as np
import pymupdf

from . import index
from .config import settings
from .embeddings import embed_documents

_client = None


def get_collection():
    """One collection per embedding setup, because vector sizes differ."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    name = f"docs_{settings.embed_provider}"
    return _client.get_or_create_collection(
        name=name, metadata={"hnsw:space": "cosine"}
    )


def clean_text(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"-\n(\w)", r"\1", text)  # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(pdf_path: Path) -> list[tuple[int, str]]:
    pages = []
    with pymupdf.open(pdf_path) as doc:
        if not doc.is_pdf or doc.needs_pass:
            raise ValueError("Please supply an unlocked PDF.")
        for i, page in enumerate(doc, start=1):
            text = clean_text(page.get_text("text"))
            if not text and settings.ocr:
                text = clean_text(
                    page.get_text(textpage=page.get_textpage_ocr(dpi=200, full=True))
                )
            elif text and settings.tables:
                for table in page.find_tables().tables:
                    text += "\n\n" + table.to_markdown()
            if text:
                pages.append((i, text))
    return pages


def chunk_text(text: str, chunk_words: int, overlap_words: int) -> list[str]:
    """Paragraph-aware chunking by word count (roughly 1 word = 1.3 tokens)."""
    if not 0 <= overlap_words < chunk_words:
        raise ValueError("Overlap must be smaller than chunk size")
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    words_in_chunk: list[str] = []
    chunks: list[str] = []

    def flush():
        if words_in_chunk:
            chunks.append(" ".join(words_in_chunk))

    for para in paragraphs:
        para_words = para.split()
        # Very long paragraph: split it on its own
        while len(para_words) > chunk_words:
            if words_in_chunk:
                flush()
                words_in_chunk.clear()
            chunks.append(" ".join(para_words[:chunk_words]))
            para_words = para_words[chunk_words - overlap_words :]
        if len(words_in_chunk) + len(para_words) > chunk_words and words_in_chunk:
            flush()
            keep = min(overlap_words, chunk_words - len(para_words))
            words_in_chunk[:] = words_in_chunk[-keep:] if keep else []
        words_in_chunk.extend(para_words)
    flush()
    return [c for c in chunks if len(c.split()) >= 5]


def page_chunks(text):
    if not settings.semantic_chunks:
        return chunk_text(text, settings.chunk_words, settings.chunk_overlap_words)
    sentences = re.split(r"(?<=[.!?])\s+|\n\n+", text)
    vectors = np.array(embed_documents(sentences))
    vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)
    groups = [sentences[0]]
    for i, sentence in enumerate(sentences[1:], 1):
        if (
            vectors[i - 1] @ vectors[i] < settings.semantic_threshold
            and len(groups[-1].split()) >= 40
        ):
            groups.append(sentence)
        else:
            groups[-1] += " " + sentence
    if len(groups) > 1 and len(groups[-1].split()) < 5:
        tail = groups.pop()
        groups[-1] += " " + tail
    return [
        c
        for group in groups
        for c in chunk_text(group, settings.chunk_words, settings.chunk_overlap_words)
    ]


def stored_path(doc_id):
    if not re.fullmatch(r"[a-f0-9]{64}", doc_id):
        return None
    return settings.pdf_dir / f"{settings.embed_provider}-{doc_id}.pdf"


def ingest_pdf(pdf_path: Path, original_name: str) -> dict:
    with pdf_path.open("rb") as f:
        doc_id = hashlib.file_digest(f, "sha256").hexdigest()
    with index.lock:
        if get_collection().get(where={"doc_id": doc_id}, limit=1)["ids"]:
            raise ValueError("This PDF is already indexed.")
        return _store(pdf_path, original_name, doc_id)


def _store(pdf_path, original_name, doc_id):
    pages = extract_pages(pdf_path)
    if not pages:
        raise ValueError("No extractable text found (try enabling OCR).")

    ids, texts, metas = [], [], []
    for page_no, text in pages:
        for idx, chunk in enumerate(page_chunks(text)):
            ids.append(f"{doc_id}-p{page_no}-c{idx}")
            texts.append(chunk)
            metas.append(
                {
                    "doc_id": doc_id,
                    "file": original_name,
                    "page": page_no,
                    "chunk_index": idx,
                }
            )

    if not texts:
        raise ValueError("PDF contains no usable passages.")
    embeddings = embed_documents(texts)
    target = stored_path(doc_id)
    pdf_path.replace(target)
    index.invalidate()
    try:
        get_collection().add(
            ids=ids, documents=texts, embeddings=embeddings, metadatas=metas
        )
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {
        "doc_id": doc_id,
        "filename": original_name,
        "pages": len(pages),
        "chunks": len(texts),
    }


def list_documents() -> list[dict]:
    data = get_collection().get(include=["metadatas"])
    docs: dict[str, dict] = {}
    for m in data["metadatas"]:
        d = docs.setdefault(
            m["doc_id"], {"doc_id": m["doc_id"], "file": m["file"], "chunks": 0}
        )
        d["chunks"] += 1
    return list(docs.values())


def delete_document(doc_id: str) -> None:
    with index.lock:
        index.invalidate()
        get_collection().delete(where={"doc_id": doc_id})
        path = stored_path(doc_id)
        if path:
            path.unlink(missing_ok=True)
