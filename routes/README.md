# Routes

HTTP layer for the application, built with FastAPI. Each module defines an
`APIRouter` and is a thin adapter: request/response typing, dependency
injection and error translation live here; the real work is delegated to the
ground-truth layers (`ingestion/`, `vectorstore/`, `llm/`, `database/`).

> **Not mounted yet.** There is no `FastAPI(...)` app or `include_router(...)`
> call in the repository. These modules only define routers; see
> [Mounting](#mounting) to expose them.

## Directory layout

```
routes/
├── __init__.py     # empty package marker
├── health.py       # GET  /health    — liveness probe
├── chat.py         # POST /chat      — RAG answer
├── dashboard.py    # GET  /metrics   — latest financial metrics
└── ingest.py       # POST /upload    — PDF upload + ingestion
```

## Endpoints

| Module | Method | Path | Request | Response |
| --- | --- | --- | --- | --- |
| `health.py` | `GET` | `/health` | — | `{"status": "healthy"}` |
| `chat.py` | `POST` | `/chat` | `ChatRequest` (JSON) | `ChatResponse` |
| `dashboard.py` | `GET` | `/metrics` | — | `list[MetricRecord]` |
| `ingest.py` | `POST` | `/upload` | multipart `file` | `UploadResponse` |

### `GET /health`

Trivial liveness check. Returns `{"status": "healthy"}` with no dependencies.

### `POST /chat`

Answers a question using chunks retrieved from Azure AI Search, then a chat
model from Azure OpenAI.

```json
{
  "question": "What was total revenue?",
  "company": "Apple",
  "year": 2024
}
```

- `question` is required (`min_length=1`); `company` and `year` are optional
  and applied **independently** (company-only, year-only, both, or neither).
- Retrieval calls `BaseRetriever.invoke(query=question, company=..., year=...,
  top_k=5)` through `run_in_threadpool`, because the Azure Search client is
  synchronous.
- The system prompt is a `ChatPromptTemplate`; the chain is
  `_PROMPT | BaseChatModel`, matching the pattern used by `llm/`.
- Response: `{"answer": "..."}`. Failures are logged and returned as `500`.

### `GET /metrics`

Returns the latest `financial_metrics` row per company/year.

- Delegates to `database.metrics.get_metrics()` — the SQL is **not**
  duplicated here.
- `load_metric_rows()` is a FastAPI dependency that wraps the read and turns
  database failures into `HTTPException(500, "Failed to load financial
  metrics")`.
- The response model `MetricRecord` mirrors the table (`id`, `company`,
  `year`, the six KPI fields, `risk_factors`, `growth_drivers`,
  `created_at`); the query's internal `rn` column is ignored.
- The endpoint is a sync `def`, so FastAPI runs it in its threadpool.

### `POST /upload`

Saves an uploaded PDF to `data/raw_pdf/` and runs the ingestion pipeline.

```
POST /upload
Content-Type: multipart/form-data
file=@2024_Apple.pdf
```

- Only `.pdf` files are accepted; anything else returns `400`.
- The filename is reduced to its basename (`Path(filename).name`) to block
  path traversal, and preserved because `PdfIngester` derives company/year
  from names like `2024_Apple.pdf`.
- The file is fully written before ingestion starts (the original snippet ran
  ingestion inside the write block).
- Delegates to `BaseIngester.ingest_document(pdf_path, embeddings,
  vector_store)` via `PdfIngester`; the save and ingest run in
  `run_in_threadpool`.
- Response: `{"message", "file_name", "chunks_ingested"}`.

## Extensibility pattern

The routes depend on **contracts**, not concrete Azure classes, and resolve
them through FastAPI `Depends`:

| Route | Dependencies | Contracts |
| --- | --- | --- |
| `chat.py` | `get_retriever`, `get_chat_model` | `BaseRetriever`, `BaseChatModel` |
| `ingest.py` | `get_ingester`, `get_embeddings`, `get_vector_store` | `BaseIngester`, `Embeddings`, `BaseVectorStore` |
| `dashboard.py` | `load_metric_rows` | function boundary around `database.metrics` |

Concrete Azure clients are built in module-level `lru_cache` factories, so each
is created once per process and can still be replaced in tests via
`app.dependency_overrides`. The route bodies never import or branch on
`AzureAISearch*` / `AzureOpenAI*` directly.

## Mounting

Create a FastAPI app and include the routers, for example in `app.py`:

```python
from fastapi import FastAPI

from routes.chat import router as chat_router
from routes.dashboard import router as dashboard_router
from routes.health import router as health_router
from routes.ingest import router as ingest_router

app = FastAPI(title="Financial RAG API")

app.include_router(health_router)
app.include_router(chat_router)
app.include_router(dashboard_router)
app.include_router(ingest_router)
```

Run it with:

```powershell
.\.venv\python.exe -m uvicorn app:app --reload
```

All routers are mounted at the root, so the paths are exactly `/health`,
`/chat`, `/metrics` and `/upload`. Add a `prefix=` (for example `prefix="/api"`)
if you want them namespaced, and configure CORS before serving a browser
frontend.

## Testing

Because collaborators are injected, every route can be exercised offline with
`fastapi.testclient.TestClient` and `app.dependency_overrides`:

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes import chat as chat_module

app = FastAPI()
app.include_router(chat_module.router)
app.dependency_overrides[chat_module.get_retriever] = lambda: FakeRetriever()
app.dependency_overrides[chat_module.get_chat_model] = lambda: FakeModel()

client = TestClient(app)
response = client.post("/chat", json={"question": "What was revenue?", "company": "Apple"})
assert response.status_code == 200
```

This keeps unit tests free of Azure and PostgreSQL. The routes were verified
this way (fake retriever/model, fake metrics rows, fake ingester/embeddings/
vector store).

## Environment

`chat.py` and `ingest.py` read settings from the environment (`.env` is loaded
by `ingest.py` and by the underlying clients):

| Variable | Used by | Purpose |
| --- | --- | --- |
| `AZURE_SEARCH_ENDPOINT` | chat, ingest | Azure AI Search endpoint |
| `AZURE_SEARCH_API_KEY` | chat, ingest | Azure AI Search key |
| `AZURE_SEARCH_INDEX_NAME` | chat, ingest | Target index |
| `AZURE_OPENAI_ENDPOINT` | chat, ingest | Azure OpenAI endpoint |
| `AZURE_OPENAI_API_KEY` | chat, ingest | Azure OpenAI key |
| `AZURE_OPENAI_API_VERSION` | chat, ingest | Azure OpenAI API version |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | chat, ingest | Chat deployment (also used by extraction) |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | ingest | Embedding deployment |
| `POSTGRES_*` | ingest | Persistence via `PdfIngester` (see `database/README.md`) |

`chat.py` validates the three Search variables and raises a `RuntimeError` if
any are missing; `ingest.py` validates its embedding and Search variables the
same way. Misconfiguration surfaces as a server-side `500`.

## Dependencies

| Package | Used by |
| --- | --- |
| `fastapi` | Routers, `Depends`, `HTTPException`, `UploadFile` |
| `starlette` | `run_in_threadpool` |
| `pydantic` | Request/response models |
| `python-multipart` | Multipart upload parsing in `ingest.py` |
| `langchain-core` | `BaseChatModel`, `ChatPromptTemplate`, `Embeddings` |
| `langchain-openai` | `AzureOpenAIEmbeddings` in `ingest.py` |
| `python-dotenv` | `load_dotenv()` in `ingest.py` |

See the repository `requirements.txt` for pins.

## Notes / limitations

1. **Routers are not wired up** — without an app that calls `include_router`,
   none of these endpoints are reachable.
2. **No authentication or rate limiting** — add middleware/dependencies if the
   API is exposed beyond localhost.
3. **No CORS configuration** — browser frontends need `CORSMiddleware`.
4. **`chat.py` returns raw exception text** — `detail=str(exc)` can leak
   internal messages; return a generic 500 detail in production.
5. **Upload overwrites by filename** — re-uploading `2024_Apple.pdf` replaces
   the source PDF and appends new index records (the vector-store idempotency
   caveat). Uploads are also unbounded in size.
6. **Ingestion is heavy** — `PdfIngester.ingest_document` also runs metric
   extraction and `save_metrics`, so `/upload` needs Azure OpenAI chat and
   PostgreSQL in addition to embeddings and Search.
7. **No request tracing / structured logging** — routes log failures via the
   standard `logging` module only.
