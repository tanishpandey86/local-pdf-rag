# PDF Q&A: Retrieval-Augmented Generation over your documents

Upload PDFs, ask questions in plain language, and get answers that cite the exact page they came from.
It runs **fully locally** with [Ollama](https://ollama.com) (your documents never leave your machine) or with a hosted API such as OpenAI, switched with a single setting.

<!-- Add a screenshot or GIF here: ![App screenshot](docs/screenshot.png) -->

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
    B --> R["Retrieval: vector + keyword, RRF"]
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
  B --> C["Clean text: fix hyphenation, whitespace"]
  C --> D["Split into overlapping chunks"]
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
  API->>API: Merge rankings (RRF), apply distance cut-off
  API->>LLM: Question + numbered context passages
  LLM-->>API: Answer with [1], [2] citations
  API-->>UI: Answer + sources
  UI-->>U: Answer with clickable citations
```

The rewrite step runs only for short questions or ones containing words like "this", "it" or "they".

### How the key parts work

- **Chunking.** Paragraph-aware splitting of about 300 words with 40 words of overlap, so ideas that cross a boundary stay retrievable.
- **Hybrid search.** The vector search returns the closest chunks within `MAX_DISTANCE`. A keyword search scores chunks by whole-word, case-insensitive matches. The two ranked lists are merged with Reciprocal Rank Fusion, so a chunk that ranks well in both rises to the top.
- **Abbreviations.** Short forms like ML, NLP, LLM, RAG and CV are expanded to their full names before searching. Add your own in `backend/app/retrieve.py`.
- **Prompting.** The model is told to answer only from the numbered passages, cite them, and reply "I couldn't find this in the documents." otherwise. Temperature is low (0.1).

## Project structure

```
pdf-rag/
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
git clone https://github.com/tanishpandey86/pdf-rag.git
cd pdf-rag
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

## Evaluation

Retrieval quality is measured with a small question set.

1. Edit `eval/questions.json` and add 20 to 30 questions, each with the `expected_file` and `expected_page` that contains the answer.
2. With the backend running and your PDFs uploaded:

```bash
python eval/run_eval.py --k 5
```

It prints a hit or miss for every question and the overall hit rate at k.

Tests for the chunking and text-cleaning logic:

```bash
cd backend && pytest
```

## Troubleshooting

| Problem | Fix |
|---|---|
| Page shows "Backend offline" | Start the backend and keep its terminal open. Open `/health` to confirm. |
| Upload fails with a connection error | Ollama is not running. Start the Ollama app. |
| "model not found" | Run `ollama list` and make sure `.env` names match the models you pulled. |
| A question returns "not found" although the PDF has the answer | Raise `MAX_DISTANCE` (for example to `0.8`), or rephrase with a more specific question. |
| Scanned PDF fails to index | Scanned pages have no extractable text. OCR is not added yet. |
| `ModuleNotFoundError: No module named 'app'` | Run uvicorn from inside the `backend` folder. |
| Favicon or `public` files not loading | The folder must be named `public` in lowercase. Restart `npm run dev`. |

## Limitations

- Scanned or image-only PDFs are not supported (no OCR yet).
- Tables are extracted as plain text.
- Answer quality depends on the model. Small local models can occasionally answer beyond the context, so check the cited sources.
- Summaries cover roughly the first 12 passages of a document.
- Chat history is stored only in your browser.

## Roadmap

- [ ] Streaming responses
- [ ] Reranking with a cross-encoder
- [ ] OCR for scanned PDFs
- [ ] Table-aware extraction
- [ ] Map-reduce summaries for long documents
- [ ] Evaluation results table (local vs hosted models)
- [ ] Docker setup and hosted deployment

## Privacy

With the Ollama setup, documents, embeddings and questions stay on your machine. With the OpenAI setup, document passages and questions are sent to OpenAI's API. Uploaded PDFs and the search index are stored in `backend/data/`, which is excluded from Git.

## Contributing

Issues and pull requests are welcome. Please run `pytest` in `backend/` before opening a pull request.

## Author

Built by [Tanish Pandey](https://github.com/tanishpandey86).
