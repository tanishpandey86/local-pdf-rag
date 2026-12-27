# PDF RAG

Semantic PDF search with retrieval-augmented answers and page-level citations.
Runs fully local (Ollama) or with a hosted API, switched through `.env`.

**Stack:** FastAPI, PyMuPDF, ChromaDB, EmbeddingGemma / OpenAI embeddings, Gemma 4 / OpenAI LLM, React + Tailwind.

## Run locally

### 1. Models (Ollama)
```bash
brew install --cask ollama
ollama pull embeddinggemma
ollama pull gemma4:e4b      # pick a size that fits your RAM
```

### 2. Backend
```bash
cd backend
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # edit if needed
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                 # http://localhost:5173
```

### 4. Tests and evaluation
```bash
cd backend && pytest
python ../eval/run_eval.py --k 5   # after filling eval/questions.json
```

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| POST | /upload | Upload and index a PDF |
| GET | /documents | List indexed documents |
| DELETE | /documents/{id} | Remove a document |
| POST | /search | Retrieval only |
| POST | /ask | Retrieve + generate answer with sources |

## Notes
- Changing the embedding provider or model means re-uploading your PDFs (vector sizes differ). Collections are separated per provider.
- EmbeddingGemma prefixes live in `backend/app/embeddings.py`; verify them against the model card.
- Scanned PDFs need OCR, which is not added yet.

## Roadmap
- [ ] Streaming responses
- [ ] Hybrid search (BM25 + vectors) and reranking
- [ ] Chat history and query rewriting
- [ ] OCR for scanned PDFs
- [ ] Evaluation results table (add your numbers here)
- [ ] Deployment (hosted LLM provider)
