import json
import re
import uuid

import pymupdf
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse

from . import generate, ingest, retrieve
from .config import settings
from .schemas import (
    AskRequest,
    AskResponse,
    SearchRequest,
    SearchResponse,
    UploadResponse,
)

app = FastAPI(title="PDF RAG")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm_provider": settings.llm_provider,
        "embed_provider": settings.embed_provider,
    }


@app.post("/upload", response_model=UploadResponse)
def upload(file: UploadFile):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are allowed.")
    tmp = settings.pdf_dir / f"{uuid.uuid4().hex}.pdf"
    try:
        with tmp.open("wb") as f:
            while block := file.file.read(65536):
                if f.tell() + len(block) > settings.max_upload_mb * 1024 * 1024:
                    raise HTTPException(413, "PDF exceeds the upload limit.")
                f.write(block)
        return ingest.ingest_pdf(tmp, file.filename)
    except HTTPException:
        raise
    except (ValueError, pymupdf.FileDataError) as e:
        raise HTTPException(422, str(e))
    finally:
        tmp.unlink(missing_ok=True)


@app.get("/documents/{doc_id}/pages/{page}/{chunk}")
def preview(doc_id: str, page: int, chunk: int):
    path = ingest.stored_path(doc_id)
    if not path or not path.exists():
        raise HTTPException(404, "Page unavailable. Reindex legacy PDF.")
    result = ingest.get_collection().get(
        ids=[f"{doc_id}-p{page}-c{chunk}"], include=["documents"]
    )
    if not result["ids"]:
        raise HTTPException(404, "Passage unavailable")
    with ingest.index.lock, pymupdf.open(path) as pdf:
        p = pdf[page - 1]
        words = result["documents"][0].split()
        for start in range(0, len(words), 8):
            rects = p.search_for(" ".join(words[start : start + 8]))
            if rects:
                p.add_highlight_annot(rects)
        zoom = min(2, 1800 / max(p.rect.width, p.rect.height))
        return Response(
            p.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png"),
            media_type="image/png",
            headers={"Cache-Control": "no-store"},
        )


@app.get("/documents")
def documents():
    return ingest.list_documents()


@app.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    ingest.delete_document(doc_id)
    return {"deleted": doc_id}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    return SearchResponse(
        results=retrieve.search(req.query, req.k, req.doc_id, req.mode)
    )


def prepare(req):
    q = generate.rewrite_question(req.question, req.history)
    if retrieve.is_overview_query(q) or retrieve.is_overview_query(req.question):
        sources = retrieve.all_chunks(req.doc_id)
        return q, sources, generate.summary_prompt(q, sources)
    if not req.doc_id and re.search(
        r"\b(compare|contrast|differences?|versus|vs)\b", q, re.IGNORECASE
    ):
        docs = ingest.list_documents()
        groups = [retrieve.search(q, k=3, doc_id=d["doc_id"]) for d in docs]
        sources = [g[i] for i in range(3) for g in groups if len(g) > i][:10]
        for i, s in enumerate(sources, 1):
            s.id = i
    else:
        sources = retrieve.search(q, doc_id=req.doc_id)
    return q, sources, generate.build_prompt(q, sources)


def result(req, q, sources, text):
    text = generate.strip_thinking(text)
    if text.startswith(generate.NOT_FOUND[:20]):
        sources = []
    return AskResponse(
        answer=text, sources=sources, query=q if q != req.question else None
    )


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    try:
        q, sources, prompt = prepare(req)
        text = (
            generate._chat(prompt, generate.SYSTEM_PROMPT)
            if sources
            else generate.NOT_FOUND
        )
        return result(req, q, sources, text)
    except Exception as exc:
        raise HTTPException(502, "Check the configured model services.") from exc


@app.post("/ask/stream")
def stream(req: AskRequest):
    def events():
        try:
            q, sources, prompt = prepare(req)
            parts = []
            for token in generate.tokens(prompt) if sources else [generate.NOT_FOUND]:
                parts.append(token)
                yield json.dumps({"delta": token}) + "\n"
            yield result(req, q, sources, "".join(parts)).model_dump_json() + "\n"
        except Exception:  # noqa: BLE001 - report a terminal error after headers are sent
            yield json.dumps({"error": "Check the configured model services."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")
