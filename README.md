# Offline AI Research Paper Assistant

Upload research-paper PDFs and analyse them together with NLP and Retrieval-Augmented Generation — **entirely on your own machine**.
No cloud AI, no external vector database, no telemetry. After a one-time model download the app works without internet.

* Cited answers across many papers (every claim links to paper + page; invalid citations are removed in code)
* Literature review, research-gap analysis (evidence-supported vs. model hypothesis), paper comparison matrix, per-paper summaries
* A live **NLP pipeline panel** driven by real backend events (SSE): ingestion → extraction → cleaning → tokenization → chunking → embeddings → FAISS indexing → retrieval → context → generation → citation validation
* One-click cleanup for the next topic: delete selected papers, clear analysis history, or **Start a new research** (clears papers, vectors, history and chat; evaluation runs optional)
* An evaluation module (Precision@K, Recall@K, MRR, faithfulness proxy, citation accuracy, source coverage, timings, manual ratings) with CSV/JSON export — only computed values are ever shown

| Layer | Stack |
|---|---|
| Frontend | Next.js (App Router) · TypeScript · Tailwind CSS · shadcn/ui-style components · Zustand · TanStack Query · Framer Motion · Recharts |
| Backend | Python 3.12 · FastAPI · Pydantic · PyMuPDF · sentence-transformers · FAISS · scikit-learn · SQLite |
| Local models | `BAAI/bge-small-en-v1.5` embeddings · LLM through [Ollama](https://ollama.com) (default `llama3.2:3b`) · optional Tesseract OCR |

## Quick start (new machine)

Needs: Node.js 20+, [`uv`](https://docs.astral.sh/uv/) (`brew install uv`; it fetches Python 3.12 for you) and `make`. macOS or Linux (Windows: use WSL2).

```bash
git clone <repo> && cd offline-research-assistant
make doctor     # shows what is missing and how to install it
make install    # ONCE, needs internet: Python env + deps, npm install, embedding model, Ollama (standalone, inside the repo) + llama3.2:3b
make dev        # every day: Ollama + backend http://localhost:8000 (Swagger at /docs) + frontend http://localhost:3000  (Ctrl+C stops all)
```

`make help` lists everything: `make backend`, `make frontend`, `make ollama` (run parts separately), `make status`, `make stop`, `make test`, `make lint`, `make check` (offline readiness), `make reset-data`, and for the database `make db` (DB Browser for SQLite), `make db-shell`, `make db-summary` (read-only).
`make install` is idempotent — re-running only fetches what is missing. After it finishes you can disconnect from the internet.

Ollama is needed for generation (chat, reviews, gaps, comparison, summaries). `make install` downloads a standalone copy into `tools/` on macOS (on Linux install it from ollama.com, then `make pull-model`); an existing system Ollama is used if present.
Without it, upload/extraction/chunking/embedding/search still work and generation jobs fail with a clear `llm_unavailable` message.
Scanned PDFs need Tesseract (`brew install tesseract`, `OCR_ENABLED=true`); otherwise they are rejected with an explanation rather than silently accepted.

Full details: [docs/OFFLINE_SETUP.md](docs/OFFLINE_SETUP.md). Verify offline readiness any time: `backend/.venv/bin/python scripts/check_offline.py`.

## Repository layout

```
frontend/   Next.js app (app/, components/, features/, hooks/, lib/, services/, stores/, types/, tests)
backend/    FastAPI app (app/{api,core,schemas,repositories,services,pipelines,rag,nlp,evaluation,utils}, tests)
Makefile    one-command install / run / test (see `make help`)
scripts/    setup.sh · dev.sh · doctor.sh · ollama.sh · download_models.py · check_offline.py
docs/       API.md · ARCHITECTURE.md · FRONTEND.md · EVALUATION.md · OFFLINE_SETUP.md
models/     local model files (git-ignored)     storage/   PDFs, SQLite DB, FAISS index (git-ignored)
.env.example
```

## Tests

```bash
cd backend  && .venv/bin/python -m pytest        # extraction, cleaning, chunking, embeddings, FAISS, RAG, citation validation, jobs/SSE, API, errors
cd frontend && npm test                          # reducers, stores, API client, upload, pipeline panel, chat, citations, comparison, gaps
cd frontend && npm run typecheck && npm run lint && npm run build
```

Backend tests use a clearly-named fake LLM *only inside tests*; the product never substitutes canned output for a missing model.

## Documentation

* [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — pipelines, module map, event system, data model, security, limitations
* [docs/FRONTEND.md](docs/FRONTEND.md) — state management split, pipeline visualisation, conventions
* [docs/API.md](docs/API.md) — REST + SSE contract (also served live at `/docs`)
* [docs/EVALUATION.md](docs/EVALUATION.md) — methodology, formulas, dataset format, limits of every metric
* [docs/OFFLINE_SETUP.md](docs/OFFLINE_SETUP.md) — install, model download, running with the network off

## Privacy and security notes

PDFs, vectors and answers never leave the machine. Uploads are validated (extension, `%PDF-` header, size, duplicate hash), stored under generated names, and served only through id-based endpoints. PDF text is treated as untrusted data: prompts delimit it and tell the model to ignore instructions inside it, and a deterministic validator guarantees every returned citation maps to a retrieved chunk. The Next.js telemetry is disabled in the npm scripts; the frontend only talks to `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) and bundles its fonts locally.

## Honest limitations

A 3B local model is the default so the app runs on a typical laptop; it sometimes answers "Not reported" for information that is present and can write weakly grounded prose. Faithfulness here is a grounding *proxy* (embedding + lexical overlap), not a judge of truth. Run one backend worker. See the limitation sections in docs/ARCHITECTURE.md and docs/EVALUATION.md.
