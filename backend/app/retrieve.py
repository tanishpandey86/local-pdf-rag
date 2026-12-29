"""Hybrid search: vector similarity + case-insensitive keyword match, merged with
Reciprocal Rank Fusion. Also handles abbreviations (ML -> machine learning)."""

import re
from functools import lru_cache

from .config import settings
from .embeddings import embed_query
from .index import keyword_hits
from .ingest import get_collection
from .schemas import Source

# Extend this with terms from your own documents
ABBREVIATIONS = {
    "ml": "machine learning",
    "dl": "deep learning",
    "ai": "artificial intelligence",
    "nlp": "natural language processing",
    "llm": "large language model",
    "rag": "retrieval augmented generation",
    "cv": "computer vision",
    "genai": "generative ai",
}

STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "was",
    "were",
    "of",
    "in",
    "on",
    "to",
    "for",
    "and",
    "or",
    "what",
    "which",
    "who",
    "how",
    "why",
    "when",
    "where",
    "does",
    "do",
    "did",
    "about",
    "this",
    "that",
    "with",
    "from",
    "me",
    "tell",
    "explain",
    "give",
    "show",
    "find",
}

RRF_K = 60


def normalize(query: str) -> tuple[str, list[str]]:
    """Returns (text for the embedding model, terms for keyword matching)."""
    words = re.findall(r"[A-Za-z0-9]+", query.lower())
    expansions = [ABBREVIATIONS[w] for w in words if w in ABBREVIATIONS]

    embed_text = query.strip()
    if expansions:
        embed_text += " (" + "; ".join(expansions) + ")"
    if len(words) <= 2:
        embed_text = f"information about {embed_text}"

    terms = [w for w in words if w not in STOPWORDS and len(w) >= 2]
    terms += expansions  # multi-word phrases are matched as phrases
    return embed_text, list(dict.fromkeys(terms))


@lru_cache(maxsize=1)
def reranker():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")


def search(query: str, k=None, doc_id=None, mode=None) -> list[Source]:
    mode = mode or ("rerank" if settings.rerank else "hybrid")
    k = k or settings.top_k
    embed_text, terms = normalize(query)
    col = get_collection()
    where = {"doc_id": doc_id} if doc_id else None

    # 1) vector search
    chunks = {}
    vector_rank = []
    if mode != "bm25" and col.count():
        res = col.query(
            query_embeddings=[embed_query(embed_text)],
            n_results=max(k * 3, 15),
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        for cid, doc, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            chunks[cid] = (doc, meta, dist)
            if dist <= settings.max_distance:
                vector_rank.append(cid)

    # 2) keyword search (case-insensitive)
    keyword_rank = [] if mode == "vector" else keyword_hits(col, terms, doc_id, k * 3)
    missing = [i for i in keyword_rank if i not in chunks]
    if missing:
        extra = col.get(ids=missing, include=["documents", "metadatas"])
        for cid, doc, meta in zip(extra["ids"], extra["documents"], extra["metadatas"]):
            chunks[cid] = (doc, meta, None)

    # 3) merge with Reciprocal Rank Fusion
    fused: dict[str, float] = {}
    for ranking in (vector_rank, keyword_rank):
        for rank, cid in enumerate(ranking):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)

    if mode == "rerank" and fused:
        ids = sorted(fused, key=fused.get, reverse=True)[: max(20, k * 3)]
        scores = reranker().rerank(query, [chunks[c][0] for c in ids])
        fused = dict(zip(ids, map(float, scores), strict=True))

    sources: list[Source] = []
    for cid in sorted(fused, key=fused.get, reverse=True):
        doc, meta, dist = chunks[cid]
        sources.append(
            Source(
                id=len(sources) + 1,
                doc_id=meta["doc_id"],
                file=meta["file"],
                page=meta["page"],
                snippet=doc,
                distance=round(dist, 4) if dist is not None else None,
                score=fused[cid],
                chunk=meta["chunk_index"],
            )
        )
        if len(sources) >= k:
            break
    return sources


# ---------- overview questions (summarize, key points) ----------
OVERVIEW_HINTS = (
    "summarize",
    "summarise",
    "summary",
    "overview",
    "key points",
    "main points",
    "what is this document",
    "what is this pdf",
    "about this document",
    "about this pdf",
)


def is_overview_query(q: str) -> bool:
    ql = q.lower()
    return any(h in ql for h in OVERVIEW_HINTS)


def all_chunks(doc_id: str | None = None) -> list[Source]:
    data = get_collection().get(
        where={"doc_id": doc_id} if doc_id else None,
        include=["documents", "metadatas"],
    )
    items = sorted(
        zip(data["documents"], data["metadatas"]),
        key=lambda x: (x[1]["file"], x[1]["page"], x[1]["chunk_index"]),
    )
    return [
        Source(
            id=i + 1,
            doc_id=m["doc_id"],
            file=m["file"],
            page=m["page"],
            snippet=d,
            distance=None,
            chunk=m["chunk_index"],
        )
        for i, (d, m) in enumerate(items)
    ]
