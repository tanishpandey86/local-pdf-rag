import shutil
import uuid

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import generate, ingest, retrieve
from .config import settings
from .schemas import (AskRequest, AskResponse, SearchRequest, SearchResponse,
                      UploadResponse)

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
async def upload(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are allowed.")
    tmp = settings.pdf_dir / f"{uuid.uuid4().hex}.pdf"
    with tmp.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    if tmp.stat().st_size > settings.max_upload_mb * 1024 * 1024:
        tmp.unlink()
        raise HTTPException(413, f"File larger than {settings.max_upload_mb} MB.")
    try:
        info = ingest.ingest_pdf(tmp, file.filename)
    except ValueError as e:
        tmp.unlink(missing_ok=True)
        raise HTTPException(422, str(e))
    except Exception as e:  # corrupt PDF, embedding service down, etc.
        tmp.unlink(missing_ok=True)
        raise HTTPException(500, f"Ingestion failed: {e}")
    return info


@app.get("/documents")
def documents():
    return ingest.list_documents()


@app.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    ingest.delete_document(doc_id)
    return {"deleted": doc_id}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    return SearchResponse(results=retrieve.search(req.query, req.k, req.doc_id))


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    # Follow-ups like "what is the main use of this?" are rewritten into standalone questions
    question = generate.rewrite_question(req.question, req.history)

    if retrieve.is_overview_query(req.question) or retrieve.is_overview_query(question):
        sources = retrieve.all_chunks(req.doc_id)
    else:
        sources = retrieve.search(question, doc_id=req.doc_id)

    try:
        text = generate.answer(question, sources)
    except Exception as e:
        raise HTTPException(502, f"LLM call failed: {e}")

    if text.strip().startswith(generate.NOT_FOUND[:20]):
        sources = []            # nothing useful to cite

    return AskResponse(
        answer=text,
        sources=sources,
        query=question if question != req.question else None,
    )