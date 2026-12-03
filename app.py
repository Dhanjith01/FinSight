"""FastAPI application entry point for the Investor Intelligence platform.

Wires the HTTP layer around the existing packages:

    routes/      -> HTTP endpoints
    database/    -> PostgreSQL bootstrap + metric reads
    vectorstore/ -> Azure AI Search index/retriever
    ingestion/   -> PDF -> chunks -> vector store -> metrics
    rag/, llm/   -> extraction pipeline used by ingestion

The dashboard is rendered with Jinja2 at ``/`` and its static assets are
served from ``/static``. JSON endpoints live under ``/api``.
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database.create_tables import create_tables
from database.metrics import get_metrics
from database.postgres_sql import create_database
from routes.chat import router as chat_router
from routes.dashboard import router as dashboard_router
from routes.health import router as health_router
from routes.ingest import router as ingest_router
from vectorstore.index.azure_ai_search_index_manager import AzureAISearchIndexManager

load_dotenv()

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create the database, table and vector index on startup.

    Startup work is best-effort: a missing database or Azure resource should not
    stop the dashboard from booting. Failures are logged and the endpoints that
    need the service will surface their own errors.
    """
    try:
        create_database()
        create_tables()
    except Exception:
        logger.exception(
            "Database initialization failed; continuing without it."
        )

    try:
        AzureAISearchIndexManager().create_index(
            endpoint=os.getenv("AZURE_SEARCH_ENDPOINT", ""),
            api_key=os.getenv("AZURE_SEARCH_API_KEY", ""),
            index_name=os.getenv("AZURE_SEARCH_INDEX_NAME", ""),
            embedding_dimensions=int(
                os.getenv("AZURE_SEARCH_EMBEDDING_DIMENSIONS", "1536")
            ),
        )
    except Exception:
        logger.exception(
            "Vector index initialization failed; continuing without it."
        )

    yield


app = FastAPI(
    title="AI-Powered Investor Intelligence Platform",
    description=(
        "Ingest corporate reports, extract financial KPIs and query the "
        "resulting knowledge base with an AI analyst."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Health is intentionally mounted at the root so probes can hit /health.
app.include_router(health_router)

# JSON endpoints consumed by the dashboard's front end.
app.include_router(chat_router, prefix="/api", tags=["Chat"])
app.include_router(ingest_router, prefix="/api", tags=["Ingestion"])
app.include_router(dashboard_router, prefix="/api", tags=["Dashboard"])

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "static")),
    name="static",
)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _load_dashboard_metrics() -> list[dict]:
    """Load metric rows for the server-rendered dashboard.

    The page should still render an empty state if PostgreSQL is unavailable,
    so reader failures are logged instead of raised.
    """
    try:
        return get_metrics()
    except Exception:
        logger.exception("Failed to load dashboard metrics")
        return []


@app.get("/", include_in_schema=False)
def dashboard(request: Request):
    """Render the investor-intelligence dashboard."""
    metrics = _load_dashboard_metrics()
    companies = {row.get("company") for row in metrics if row.get("company")}

    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "metrics": metrics,
            "total_companies": len(companies),
            "total_reports": len(metrics),
        },
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000)
