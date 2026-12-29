# PDF Q&A: Retrieval-Augmented Generation over your documents

Upload PDFs, ask questions in plain language, and get answers that cite the exact page they came from.
It runs **fully locally** with [Ollama](https://ollama.com) (your documents never leave your machine) or with a hosted API such as OpenAI, switched with a single setting.

![Local question and highlighted PDF citation](docs/demo.gif)

[Full interface screenshot](docs/screenshot.png)

## Features

- **Grounded answers with citations.** Every claim points to a numbered source with file name and page. Citations in the answer are clickable and open the matching passage.
- **Hybrid retrieval.** Vector similarity and case-insensitive keyword search are merged with Reciprocal Rank Fusion, so exact terms and abbreviations (like "ML") work as well as meaning-based matches.
- **Follow-up questions.** A vague question like "what is the main use of this?" is rewritten into a standalone question using the chat history before searching.
- **Honest "not found".** If the documents don't contain the answer, the app says so instead of guessing, and hides the sources.
- **Summaries.** Questions like "summarize this document" use the document's passages in page order instead of similarity search.
- **Local or hosted models.** Ollama (EmbeddingGemma and Gemma 4) or OpenAI, chosen in `.env`.
- **Document management.** Upload several PDFs, search all of them or just one, and delete documents.
- **Polished UI.** Pastel highlighter theme, smooth transitions, collapsible sources, persistent chat history in the browser.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS 4, react-markdown |
| Backend | Python, FastAPI, Uvicorn |
| PDF parsing | PyMuPDF |
| Vector database | ChromaDB (persistent, cosine distance) |
| Embeddings | EmbeddingGemma (Ollama) or `text-embedding-3-small` (OpenAI) |
| LLM | Gemma 4 (Ollama) or `gpt-4o-mini` (OpenAI) |

## Architecture

```mermaid
flowchart LR
  U([User]) --> F["React UI"]
  F -- "REST / JSON" --> B["FastAPI backend"]
  subgraph Backend
    B --> I["Ingestion: PyMuPDF and chunking"]
    B --> R["Retrieval: vector + BM25, RRF, optional MiniLM"]
    B --> G["Generation: prompt and LLM call"]
  end
  I --> E["Embedding model"]
  R --> E
  I --> C[("ChromaDB")]
  R --> C
  G --> L["LLM"]
  E -.-> O["Ollama (local) or OpenAI"]
  L -.-> O
```

### Workflow 1: indexing a PDF

```mermaid
flowchart TD
  A["Upload PDF"] --> B["Extract text page by page"]
  B --> C["OCR fallback, table extraction, text cleanup"]
  C --> D["Paragraph or semantic chunking"]
  D --> E["Attach metadata: file, page, chunk index"]
  E --> F["Create embeddings"]
  F --> G[("Store in ChromaDB")]
```

### Workflow 2: answering a question

```mermaid
sequenceDiagram
  participant U as User
  participant UI as React UI
  participant API as FastAPI
  participant DB as ChromaDB
  participant LLM as LLM
  U->>UI: Ask a question
  UI->>API: POST /ask (question + recent history)
  API->>LLM: Rewrite follow-up as a standalone question
  API->>DB: Vector search and keyword search
  DB-->>API: Candidate chunks
  API->>API: Filter vectors, fuse ranks, optionally rerank
  API->>LLM: Question + numbered context passages
  LLM-->>API: Answer with [1], [2] citations
  API-->>UI: Answer + sources
  UI-->>U: Answer with clickable citations
```

The rewrite step runs only for short questions or ones containing words like "this", "it" or "they".

### How the key parts work

- **Chunking.** Paragraph-aware splitting of about 300 words with 40 words of overlap, so ideas that cross a boundary stay retrievable.
- **Hybrid search.** The vector search returns the closest chunks within `MAX_DISTANCE`. SQLite FTS5 ranks passages with BM25. A single worker builds the in-memory index on first search and rebuilds it after uploads or deletions. The two ranked lists are merged with Reciprocal Rank Fusion, so a chunk that ranks well in both rises to the top.
- **Abbreviations.** Short forms like ML, NLP, LLM, RAG and CV are expanded to their full names before searching. Add your own in `backend/app/retrieve.py`.
- **Prompting.** The model is told to answer only from the numbered passages, cite them, and reply "I couldn't find this in the documents." otherwise. Temperature is low (0.1).

## Project structure

```
local-pdf-rag/
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI routes
│   │   ├── config.py       # settings from .env
│   │   ├── ingest.py       # PDF -> chunks -> embeddings -> Chroma
│   │   ├── retrieve.py     # hybrid search, abbreviations, overview queries
│   │   ├── generate.py     # prompts, LLM calls, follow-up rewriting
│   │   ├── embeddings.py   # Ollama / OpenAI embedding calls
│   │   └── schemas.py      # request and response models
│   ├── data/               # uploaded PDFs and the Chroma index (git-ignored)
│   ├── tests/              # unit tests
│   ├── .env.example        # settings template
│   └── requirements.txt
├── frontend/               # React + Vite + Tailwind app
├── eval/                   # retrieval evaluation script and questions
└── README.md
```

## Getting started

### Prerequisites

- **Python 3.11 or newer**
- **Node.js 18 or newer** (with npm)
- **Git**
- **[Ollama](https://ollama.com/download)** for the fully local setup (skip this if you will only use OpenAI)
- Enough memory for the model you choose. For example, `gemma4:e4b` runs comfortably on a machine with 16 GB of RAM.

### 1. Clone the repository

```bash
git clone https://github.com/tanishpandey86/local-pdf-rag.git
cd local-pdf-rag
```

### 2. Pull the models (local setup)

```bash
ollama pull embeddinggemma
ollama pull gemma4:e4b      # pick a size that fits your RAM
```

Make sure Ollama is running (the menu bar app, or `ollama serve`).

### 3. Start the backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

The API is now at http://localhost:8000, with interactive docs at http://localhost:8000/docs.

### 4. Start the frontend (in a second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open the address Vite prints, normally http://localhost:5173.

### 5. Use it

1. Add a PDF from the sidebar.
2. Select a document, or leave "All documents" selected.
3. Ask a question. Click a citation to see the passage behind it.

## Configuration

All settings live in `backend/.env` (copy it from `.env.example`).

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `ollama` | `ollama` or `openai` for answer generation |
| `EMBED_PROVIDER` | `ollama` | `ollama` or `openai` for embeddings |
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama is running |
| `OLLAMA_LLM_MODEL` | `gemma4:e4b` | Chat model used with Ollama |
| `OLLAMA_EMBED_MODEL` | `embeddinggemma` | Embedding model used with Ollama |
| `OPENAI_API_KEY` | empty | Needed only for the OpenAI provider |
| `OPENAI_LLM_MODEL` | `gpt-4o-mini` | Chat model used with OpenAI |
| `OPENAI_EMBED_MODEL` | `text-embedding-3-small` | Embedding model used with OpenAI |
| `CHUNK_WORDS` | `300` | Approximate chunk size in words |
| `CHUNK_OVERLAP_WORDS` | `40` | Overlap between neighbouring chunks |
| `TOP_K` | `6` | Passages sent to the model |
| `MAX_DISTANCE` | `0.6` | Cosine distance cut-off for vector hits (lower is stricter) |
| `MAX_UPLOAD_MB` | `25` | Upload size limit |

> **Changing the embedding provider or model means re-uploading your PDFs.** Vector sizes differ between models, so each provider uses its own collection.

### Using OpenAI instead of Ollama

```env
LLM_PROVIDER=openai
EMBED_PROVIDER=openai
OPENAI_API_KEY=your-key-here
```

## API reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Status and active providers |
| `POST` | `/upload` | Upload and index a PDF (multipart form, field `file`) |
| `GET` | `/documents` | List indexed documents |
| `DELETE` | `/documents/{doc_id}` | Remove a document from the index |
| `POST` | `/search` | Retrieval only, returns ranked passages |
| `GET` | `/documents/{doc_id}/pages/{page}/{chunk}` | Render a highlighted PNG from a citation |
| `POST` | `/ask/stream` | Same input as /ask. NDJSON deltas followed by a complete answer or an error |
| `POST` | `/ask` | Retrieve, then generate an answer with sources |

Example:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is machine learning?", "doc_id": null, "history": []}'
```

Response:

```json
{
  "answer": "Machine learning is ... [1]",
  "sources": [{"id": 1, "file": "doc.pdf", "page": 3, "snippet": "...", "distance": 0.31}],
  "query": null
}
```

## Retrieval options

Use one API worker. Set options in `backend/.env` and restart. Reindex after changing extraction or chunking.

- Enable `OCR=true` for pages without native text. Install English Tesseract data and point `TESSDATA_PREFIX` to its tessdata directory. `TABLES=true` appends detected tables in Markdown.
- Enable `SEMANTIC_CHUNKS=true` to split at topic changes using sentence embedding cosine similarity below `SEMANTIC_THRESHOLD=0.65`. This adds embedding calls during upload.
- Install `pip install -r backend/requirements-rerank.txt` and set `RERANK=true` for a local MiniLM cross-encoder. First use downloads weights from Hugging Face. Hybrid retrieval works without these dependencies.
- Select all documents and ask “Compare site counts across the reports” for up to three hits per document, capped at ten total. Summaries reduce batches of eight passages recursively before generating the final answer.
- Uploads use a SHA-256 ID within each provider. Deleting a new document removes its stored PDF and index entries. Older random filenames cannot be matched reliably. Back up originals, remove old index entries and upload again for previews. Check legacy files manually before removing any. Use a fresh data directory when switching embedding models within a provider.

```bash
curl -F 'file=@report.pdf' http://localhost:8000/upload
curl -H 'Content-Type: application/json' -d '{"query":"site count","mode":"bm25","k":5}' http://localhost:8000/search
curl -N -H 'Content-Type: application/json' -d '{"question":"Compare the reports"}' http://localhost:8000/ask/stream
```

Search modes are `bm25`, `vector`, `hybrid` and `rerank`. Score is RRF rank fusion or a cross-encoder score when reranking. Distance is null when no vector distance was computed.

## Local containers

With Docker Compose and host Ollama reachable at host.docker.internal:11434, run `docker compose up --build` and open http://localhost:8080. The API listens on localhost:8000 and stores data in a named volume. Stop with `docker compose down`. Use only on a trusted local machine. The API has no authentication.

## Try the sample reports

With the backend environment active, run these commands from the repository root to generate three synthetic PDFs locally.

```bash
mkdir -p sample-reports
python -c "from eval.run_eval import build, Path; print(*build(Path('sample-reports')), sep='\n')"
```

1. Upload `North.pdf` and `South.pdf` from `sample-reports/`. Select all documents.
2. Ask **How many sampling sites did Project Heron visit?** Open the citation and check that page 2 of `North.pdf` says **18**.
3. Ask **Compare the site counts for Heron and Cedar.** Check for **18** and **42** respectively. Cedar’s count appears on page 2 of `South.pdf`.

## Evaluation

A local run with EmbeddingGemma and three synthetic field reports (24 pages) gave these results on 51 answerable questions.

| Retrieval | Hit@5 | MRR@5 | All required pages @5 | Median search |
|---|---:|---:|---:|---:|
| BM25 | 100% | 0.882 | 100% | 0.5 ms |
| Vector | 100% | 0.990 | 100% | 24.4 ms |
| Hybrid | 100% | 0.990 | 100% | 26.2 ms |
| Hybrid + MiniLM | 100% | 1.000 | 100% | 45.4 ms |

These short, repetitive reports make retrieval easy. Hit counts any relevant page. MRR measures the first relevant rank. Search timing excludes answer generation. The follow-up uses its standalone wording. Two unanswerable questions are reserved for answer review. No faithfulness score has been assigned.

Run from the repository root with the backend environment active and local Ollama running. Each run uses temporary storage.

```bash
python eval/run_eval.py --k 5 --modes bm25 vector hybrid rerank
python eval/review.py collect review.jsonl
# Review the generated answers against their citations before scoring.
python eval/review.py score review.jsonl
(cd backend && python -m pytest -q)
```

Omit rerank for a base install. In each JSONL row set `claims` to the count of factual claims and `supported` to the number supported by cited evidence. Give abstentions zero claims and assess their correctness separately. The score is total supported claims divided by total claims.

## Troubleshooting

| Problem | Fix |
|---|---|
| Page shows "Backend offline" | Start the backend and keep its terminal open. Open `/health` to confirm. |
| Upload fails with a connection error | Ollama is not running. Start the Ollama app. |
| "model not found" | Run `ollama list` and make sure `.env` names match the models you pulled. |
| A question returns "not found" although the PDF has the answer | Raise `MAX_DISTANCE` (for example to `0.8`), or rephrase with a more specific question. |
| Scanned PDF fails to index | Enable OCR and check the Tesseract data path. |
| `ModuleNotFoundError: No module named 'app'` | Run uvicorn from inside the `backend` folder. |
| Favicon or `public` files not loading | The folder must be named `public` in lowercase. Restart `npm run dev`. |

## Limitations

- Highlights use text matching. Scanned pages and complex tables may have incomplete highlights.
- Large summaries can take many model calls and may lose detail. Verify citations against the page.
- Chat history stays in browser storage until cleared. Deleting a document does not clear earlier chat excerpts.

## Privacy

With the Ollama setup, documents, embeddings and questions stay on your machine. With the OpenAI setup, document passages and questions are sent to OpenAI's API. Uploaded PDFs and the search index are stored in `backend/data/`, which is excluded from Git.

## Contributing

Issues and pull requests are welcome. Please run `pytest` in `backend/` before opening a pull request.

## Author

Built by [Tanish Pandey](https://github.com/tanishpandey86).
