# Investor Intelligence — AI-Powered Financial Analyst

An end-to-end financial document intelligence platform that ingests corporate reports (10-K/annual report PDFs), extracts structured KPIs with an LLM, and exposes the results through a dashboard and a RAG-powered chat analyst.

The project combines two views of the same data:
- **Structured metrics** (revenue, net income, risk factors, etc.) stored in PostgreSQL for fast, deterministic dashboard reads.
- **Semantic document chunks** stored in Azure AI Search for retrieval-augmented question answering.

## What It Does

- Upload a company PDF report from the dashboard.
- Convert the PDF to Markdown and split it into semantic chunks.
- Embed and index chunks in Azure AI Search with company/year metadata.
- Run a RAG extraction pipeline to produce a structured `FinancialMetrics` record.
- Persist extracted KPIs to PostgreSQL.
- Display the latest metrics per company/year in a web dashboard.
- Answer free-form analyst questions using retrieved report context + Azure OpenAI chat.

## Architecture

```text
Browser (Jinja dashboard + vanilla JS)
   │
   │  GET /                 -> server-rendered dashboard (metrics from Postgres)
   │  GET /api/metrics      -> latest KPI rows (JSON)
   │  POST /api/upload      -> PDF upload + ingestion
   │  POST /api/chat        -> RAG chat answer
   │  GET /health           -> liveness
   ▼
FastAPI app (app.py, routes/)
   │
   ├─ ingestion/  ── PDF -> Markdown -> semantic chunks ──┐
   │        │                                             ▼
   │        └─ post-ingest extraction ───────────► Azure AI Search (chunks index)
   │                         │
   ├─ rag/ + llm/  ◄─────────┘  (retrieve context + structured LLM extraction / chat)
   │
   └─ database/ ─────────────────────────────────► PostgreSQL (financial_metrics)
```

### Design style

The codebase is organized as small layers with interface/implementation boundaries:

- `routes/` — HTTP adapters (request/response models, dependency injection, error mapping).
- `ingestion/` — document ingestion orchestration.
- `vectorstore/` — index management, vector-store writes, and retrieval.
- `llm/` — provider-agnostic model client, prompt contract, parser, and structured-completion builder.
- `rag/` — finance-specific prompt/model/retrieval/extraction pipeline.
- `database/` — PostgreSQL bootstrap and metric persistence/read queries.

Routes depend on contracts (e.g., `BaseRetriever`, `BaseIngester`, `BaseChatModel`) and resolve concrete Azure implementations via FastAPI `Depends` factories.

## End-to-End Flows

### 1. Upload / Ingestion (`POST /api/upload`)

1. Route validates the upload is a `.pdf` and saves it to `data/raw_pdf/`.
2. `PdfIngester.ingest_document(...)`:
   - Parses `company` and `year` from the filename (supports `2024_Apple.pdf`, `2024_AnnualReport_Apple.pdf`, `Apple_2024.pdf`).
   - Converts PDF to Markdown via `pymupdf4llm` (`data/markdown/<stem>.md`).
   - Splits Markdown into semantic chunks using LangChain `SemanticChunker` (percentile breakpointing).
   - Embeds chunks and uploads them to Azure AI Search with metadata (`company`, `year`, `source_file`, `content`, `content_vector`).
   - Retrieves indexed context and extracts structured KPIs using the RAG + LLM pipeline.
   - Persists metrics to PostgreSQL **only when both company and integer year are available**.
3. API returns `{ message, file_name, chunks_ingested }`.

### 2. Chat (`POST /api/chat`)

1. Route accepts `{ question, company?, year? }`.
2. Retriever fetches top matching chunks from Azure AI Search (`top_k=5`), applying company/year filters when provided.
3. Retrieved chunk text is injected into a financial-analyst prompt.
4. Azure OpenAI chat model generates the answer.
5. API returns `{ answer }`.

### 3. Dashboard (`GET /` and `GET /api/metrics`)

- `GET /` renders `templates/dashboard.html` with the latest metric row per `(company, year)`.
- `GET /api/metrics` returns the same data as JSON.
- The frontend uses vanilla JS for:
  - KPI comparison bars,
  - company/risk/growth inspection,
  - PDF upload progress (XHR),
  - chat requests (`fetch` to `/api/chat`).

## Tech Stack

| Area | Technology |
|---|---|
| API / server | FastAPI, Uvicorn, Pydantic v2 |
| UI | Jinja2 templates, vanilla JavaScript, CSS |
| LLM orchestration | LangChain Core (LCEL), `langchain-openai` |
| LLM provider | Azure OpenAI (chat + embeddings) |
| Vector store | Azure AI Search (`azure-search-documents`) |
| PDF conversion | `pymupdf4llm` |
| Chunking | `langchain-experimental` `SemanticChunker` |
| Database | PostgreSQL, SQLAlchemy, psycopg2 |
| Config | `python-dotenv` / environment variables |
| Local infra | Docker Compose (Postgres + pgAdmin) |

## Project Structure

```text
.
├── app.py                         # FastAPI app, lifespan bootstrap, dashboard render
├── routes/                        # HTTP endpoints (/health, /api/chat, /api/upload, /api/metrics)
├── ingestion/                     # PDF -> Markdown -> chunks -> vector store (+ extraction trigger)
│   ├── pdf_converter/             # PDF-to-Markdown conversion
│   └── chunker/                   # Semantic Markdown chunking
├── vectorstore/                   # Azure AI Search index/store/retrieve implementations
│   ├── index/
│   ├── store/
│   └── retrieve/
├── llm/                           # Azure OpenAI client, prompt/parser interfaces, structured completion
├── rag/                           # Financial extraction prompt/model/retrieval/extractor/CLI
├── database/                      # Postgres engine/bootstrap, table creation, save/read metrics
├── templates/dashboard.html       # Dashboard UI
├── static/style.css               # Dashboard styles
├── data/
│   ├── raw_pdf/                   # Uploaded/source PDFs
│   └── markdown/                  # Converted Markdown outputs
├── docker-compose.yml             # Local Postgres + pgAdmin
├── dockerfile                     # App container image
├── requirements.txt
└── .env.example
```

## Setup

### Prerequisites

- Python 3.12+ (recommended)
- Azure OpenAI resource (chat + embedding deployments)
- Azure AI Search service/index access
- PostgreSQL (local Docker Compose or external instance)

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in values:

```powershell
Copy-Item .env.example .env
```

Required settings (used by different parts of the app):

| Variable | Used for |
|---|---|
| `AZURE_OPENAI_API_KEY` | Azure OpenAI auth |
| `AZURE_OPENAI_API_VERSION` | Azure OpenAI API version |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | Chat model deployment (chat + extraction) |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Embedding deployment (ingestion) |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search endpoint |
| `AZURE_SEARCH_API_KEY` | Azure AI Search key |
| `AZURE_SEARCH_INDEX_NAME` | Search index name |
| `AZURE_SEARCH_EMBEDDING_DIMENSIONS` | Vector dimensions (e.g. `1536` for ada-002) |
| `POSTGRES_HOST` | Postgres host |
| `POSTGRES_PORT` | Postgres port |
| `POSTGRES_USER` | Postgres user |
| `POSTGRES_PASSWORD` | Postgres password |
| `POSTGRES_DATABASE` | Postgres database name |

### 4. (Optional) Start local Postgres + pgAdmin

```powershell
docker compose up -d
```

This starts:
- PostgreSQL on `localhost:5432`
- pgAdmin on `http://localhost:5050`

Notes:
- `docker-compose.yml` provides local dev defaults for Postgres/pgAdmin.
- The app reads Postgres settings from `.env` (`POSTGRES_*`). Make sure they match the running database.
- `database/postgres_sql.py` connects with `sslmode=prefer` (works for local non-SSL Postgres and SSL-enabled servers).

## Running the App

Start the API/dashboard server:

```powershell
python -m uvicorn app:app --reload
```

Or:

```powershell
python app.py
```

Then open:
- Dashboard: `http://localhost:8000/`
- Health check: `http://localhost:8000/health`

On startup, the app attempts to:
- create the Postgres database/table (best-effort),
- create/update the Azure AI Search index (best-effort).

Startup failures are logged so the UI can still boot; affected endpoints will return errors if their dependencies are unavailable.

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness probe |
| `GET` | `/` | Server-rendered dashboard |
| `GET` | `/api/metrics` | Latest extracted metrics per company/year |
| `POST` | `/api/upload` | Upload and ingest a PDF report (`multipart/form-data`, field: `file`) |
| `POST` | `/api/chat` | Ask a question over ingested reports |

### Chat request example

```json
{
  "question": "What were Apple's main risk factors?",
  "company": "Apple",
  "year": 2024
}
```

`company` and `year` are optional filters.

## CLI / Module Entry Points

Run from the repository root:

```powershell
# Convert PDFs in data/raw_pdf to Markdown
python -m ingestion.pdf_converter.pdf_converter

# Demo semantic chunking on a sample markdown file
python -m ingestion.chunker.semantic_chunker

# Ingest all PDFs from data/raw_pdf (also runs metric extraction + DB save)
python -m ingestion.pdf_ingester

# Extract financial metrics via RAG (optionally persist when both filters are provided)
python -m rag.main --company Apple --year 2024

# Debug Azure AI Search retrieval (no LLM call)
python -m rag.retrieval_debug "total revenue" --company Apple --year 2024 --top 5

# Create DB/table manually
python -m database.create_tables
```

## Data Model (PostgreSQL)

`financial_metrics` stores one row per extraction run:

- identity/context: `id`, `company`, `year`, `created_at`
- KPIs: `revenue`, `net_income`, `operating_income`, `cash_flow`, `total_assets`, `total_liabilities`
- qualitative: `risk_factors`, `growth_drivers`

The dashboard/read API returns the **latest row per `(company, year)`** based on `created_at`.

## Design Notes / Tradeoffs

- **Dual storage model:** Postgres is optimized for structured KPI display; Azure AI Search is optimized for document retrieval. This improves UX but introduces cross-store consistency considerations.
- **Semantic chunking:** Uses embedding-based boundaries for better semantic coherence, but chunking cost/shape depends on the embedding model and content.
- **Structured extraction resilience:** `StructuredCompletion` tries native structured output first, then falls back to prompted JSON + Pydantic parsing.
- **Interface-driven layers:** Makes components swappable and easier to test with dependency overrides, at the cost of some abstraction/boilerplate.
- **Best-effort startup:** The app can boot even when DB/search setup fails, but related features will fail at request time.

## Current Limitations (Important)

- **Retrieval is keyword-based today:** chunks store `content_vector`, but `AzureAISearchRetriever` currently uses `search_text` (no vector query/hybrid query yet).
- **Ingestion is synchronous:** `/api/upload` runs the full pipeline in-request (convert, chunk, embed, upload, extract, persist), which can be slow for large reports.
- **No idempotent upsert:** re-ingesting the same file can duplicate search documents and insert another metrics row (dashboard shows latest per company/year).
- **Filename-based metadata:** company/year are inferred from PDF filenames; unexpected names may skip DB persistence.
- **Limited hardening:** no auth/rate limiting/CORS config, minimal observability, and no automated test suite in the repo.
- **Local dev caveat:** `docker-compose.yml` sets `POSTGRES_DATABASE` for the app; ensure your local DB name/env alignment matches your Postgres setup.

## Docker

Build and run the app container:

```powershell
docker build -f dockerfile -t investor-intelligence .
docker run --env-file .env -p 8000:8000 investor-intelligence
```

For local development, Postgres/pgAdmin are provided separately via `docker-compose.yml`.
