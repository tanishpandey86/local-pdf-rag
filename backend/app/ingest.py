"""PDF -> text -> chunks -> embeddings -> Chroma."""
import re
import uuid
from pathlib import Path

import chromadb
import pymupdf

from .config import settings
from .embeddings import embed_documents

_client = None


def get_collection():
    """One collection per embedding setup, because vector sizes differ."""
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    name = f"docs_{settings.embed_provider}"
    return _client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


def clean_text(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"-\n(\w)", r"\1", text)          # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pages(pdf_path: Path) -> list[tuple[int, str]]:
    pages = []
    with pymupdf.open(pdf_path) as doc:
        for i, page in enumerate(doc, start=1):
            text = clean_text(page.get_text("text"))
            if text:
                pages.append((i, text))
    return pages


def chunk_text(text: str, chunk_words: int, overlap_words: int) -> list[str]:
    """Paragraph-aware chunking by word count (roughly 1 word = 1.3 tokens)."""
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
            words_in_chunk[:] = words_in_chunk[-overlap_words:] if overlap_words else []
        words_in_chunk.extend(para_words)
    flush()
    return [c for c in chunks if len(c.split()) >= 5]


def ingest_pdf(pdf_path: Path, original_name: str) -> dict:
    pages = extract_pages(pdf_path)
    if not pages:
        raise ValueError("No extractable text found (scanned PDF? OCR is not added yet).")

    doc_id = uuid.uuid4().hex[:12]
    ids, texts, metas = [], [], []
    for page_no, text in pages:
        for idx, chunk in enumerate(chunk_text(text, settings.chunk_words, settings.chunk_overlap_words)):
            ids.append(f"{doc_id}-p{page_no}-c{idx}")
            texts.append(chunk)
            metas.append({"doc_id": doc_id, "file": original_name, "page": page_no, "chunk_index": idx})

    embeddings = embed_documents(texts)
    get_collection().add(ids=ids, documents=texts, embeddings=embeddings, metadatas=metas)
    return {"doc_id": doc_id, "filename": original_name, "pages": len(pages), "chunks": len(texts)}


def list_documents() -> list[dict]:
    data = get_collection().get(include=["metadatas"])
    docs: dict[str, dict] = {}
    for m in data["metadatas"]:
        d = docs.setdefault(m["doc_id"], {"doc_id": m["doc_id"], "file": m["file"], "chunks": 0})
        d["chunks"] += 1
    return list(docs.values())


def delete_document(doc_id: str) -> None:
    get_collection().delete(where={"doc_id": doc_id})
