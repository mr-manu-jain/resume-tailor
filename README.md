# reZOOMe

Local-first MVP for **authorized ATS testing** and **LaTeX resume tailoring**.

> **Important:** This system is for authorized ATS testing and resume
> screening-quality evaluation. It supports both truthful candidate
> tailoring and synthetic ATS test profile generation. It is **generic** —
> no candidate, company, role, job description, employer, or skill is
> hardcoded into prompts or output. Everything at runtime is derived from
> the user-pasted LaTeX resume, the user-pasted JD, the selected mode, the
> selected transformation level, and (optionally) similar local RAG
> examples.

---

## Stack

| Layer | Tech |
| --- | --- |
| Frontend | Next.js 15 (App Router) + React 19 + TypeScript + Tailwind, dark theme |
| Backend | FastAPI (Python 3.11+) |
| Orchestration | LangChain Python (deterministic chain — **no** autonomous agents) |
| LLM providers | OpenAI **and/or** Groq (auto-detected from env). Mock fallback runs the full pipeline offline. |
| Validation | Pydantic v2 schemas everywhere |
| Storage | Local filesystem + JSON under `./data/` |
| RAG | Local lexical similarity over `./data/rag_examples.json` |
| LaTeX → PDF | `tectonic` (preferred) or `latexmk -no-shell-escape`. Pipeline degrades gracefully if neither is installed. |
| PDF text / pages | `pdftotext`/`pdfinfo` if available, with `pypdf` as a pure-Python fallback. |

---

## Quick start

```bash
# 1. Backend
cd backend
uv venv .venv --python 3.13
source .venv/bin/activate
uv pip install -e ".[dev]"
cp ../.env.example .env       # optional — leave keys blank to use the mock
uvicorn app.main:app --reload --host 127.0.0.1 --port 8787

# 2. Frontend (in a second terminal)
cd ../frontend
pnpm install
echo "NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8787" > .env.local
pnpm dev
```

Then open <http://localhost:3000>.

### Optional: enable real PDF compilation

```bash
brew install tectonic poppler
```

Without these the pipeline still produces tailored `.tex` and a partial
quality report; the UI surfaces a `LATEX_COMPILER_NOT_AVAILABLE` warning.

### Optional: enable a real LLM provider

Set either of these in `backend/.env`:

```
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk-...
```

Routing is automatic: model strings containing a `/` (e.g.
`openai/gpt-oss-120b`) go to Groq; others go to OpenAI. If neither key is
set the deterministic `MockModelClient` runs the full pipeline.

---

## Architecture

```
backend/
  app/
    api/              FastAPI routes + error envelope
    chains/           Deterministic LangChain steps + TailorResumeChain
    core/             Pydantic types, constants, controlled exceptions
    latex/            Parser, placeholders, validator, compile, pdf text, filename
    llm/              callJsonModel client + 6 prompt templates + MockModelClient
    rag/              VectorStoreProvider interface + LocalVectorStoreProvider
    storage/          StorageProvider interface + LocalStorageProvider + future stubs
    ats/              Quality scoring (ATS keyword coverage, realism, etc.)
    services.py       Glue between routes, chains, storage
    main.py           FastAPI entrypoint

frontend/
  app/                Next.js App Router
  components/         TailorForm, ResultPanel, ProgressTimeline, ApplicationsTable, ...
  lib/                API client + shared TS types

data/                 Local-first runtime data (gitignored)
  jobs/<id>/          original.tex, template_with_placeholders.tex, tailored.tex,
                      tailored.pdf, quality_report.json, metadata.json
  applications.json
  rag_examples.json
```

The MVP user id is hardcoded to `local_user_001` (per spec).

---

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/tailor` | Run the full tailoring pipeline |
| GET | `/api/tailor/{id}/download/pdf` | Download tailored PDF |
| GET | `/api/tailor/{id}/download/tex` | Download tailored `.tex` |
| POST | `/api/applications` | Save an application |
| GET | `/api/applications` | List applications |
| PATCH | `/api/applications/{id}` | Update status / notes |
| DELETE | `/api/applications/{id}` | Delete |
| GET | `/api/applications/export` | CSV export |
| GET | `/api/health` | Liveness + provider readiness |

All errors use the controlled envelope:

```json
{ "error": true, "code": "MISSING_LATEX_INPUT", "message": "...", "details": null }
```

---

## What is NOT implemented (by design)

* Auth0 / login
* MongoDB Atlas
* Postgres + pgvector
* Cloud user accounts
* Cloud object storage

The interfaces for these (`StorageProvider`, `VectorStoreProvider`) are
defined and stubbed under `app/storage/future.py` and `app/rag/future.py`
so that swapping the local backend for a cloud one later is a single
wiring change.

---

## Tests

```bash
cd backend
source .venv/bin/activate
pytest -q
```

Tests cover the LaTeX parser, validator, filename generator, RAG retrieval
(threshold + filters), and locked-field integrity using a generic fixture
resume + JD that contain **no** real candidate / company / role data.
