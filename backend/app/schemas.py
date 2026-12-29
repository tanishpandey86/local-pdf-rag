from typing import Literal

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    pages: int
    chunks: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    mode: Literal["vector", "bm25", "hybrid", "rerank"] | None = None
    k: int | None = Field(default=None, ge=1, le=50)
    doc_id: str | None = None


class Source(BaseModel):
    id: int
    doc_id: str
    file: str
    page: int
    snippet: str
    distance: float | None
    score: float | None = None
    chunk: int | None = None


class SearchResponse(BaseModel):
    results: list[Source]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    doc_id: str | None = None
    history: list[ChatTurn] = []


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    query: str | None = (
        None  # the standalone question actually searched, if it was rewritten
    )
