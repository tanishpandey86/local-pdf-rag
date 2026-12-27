"""Embedding + LLM provider calls (Ollama local or OpenAI hosted)."""
import httpx
from openai import OpenAI

from .config import settings

# EmbeddingGemma expects task prefixes. Verify against the model card.
QUERY_PREFIX = "task: search result | query: "
DOC_PREFIX = "title: none | text: "

_openai_client = None


def _openai() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=settings.openai_api_key)
    return _openai_client


def _ollama_embed(texts: list[str]) -> list[list[float]]:
    r = httpx.post(
        f"{settings.ollama_url}/api/embed",
        json={"model": settings.ollama_embed_model, "input": texts},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["embeddings"]


def embed_documents(texts: list[str], batch: int = 32) -> list[list[float]]:
    out: list[list[float]] = []
    for i in range(0, len(texts), batch):
        part = texts[i : i + batch]
        if settings.embed_provider == "openai":
            resp = _openai().embeddings.create(model=settings.openai_embed_model, input=part)
            out.extend(d.embedding for d in resp.data)
        else:
            out.extend(_ollama_embed([DOC_PREFIX + t for t in part]))
    return out


def embed_query(text: str) -> list[float]:
    if settings.embed_provider == "openai":
        resp = _openai().embeddings.create(model=settings.openai_embed_model, input=[text])
        return resp.data[0].embedding
    return _ollama_embed([QUERY_PREFIX + text])[0]
