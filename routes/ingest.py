"""PDF upload and ingestion endpoint."""

from __future__ import annotations

import logging
import os
import shutil
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from langchain_core.embeddings import Embeddings
from langchain_openai import AzureOpenAIEmbeddings
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from ingestion.interface import BaseIngester
from ingestion.pdf_ingester import PdfIngester
from vectorstore.store.azure_ai_search_vector_store import AzureAISearchVectorStore
from vectorstore.store.store_interface import BaseVectorStore

load_dotenv()

logger = logging.getLogger(__name__)

router = APIRouter()

_REPO_ROOT = Path(__file__).resolve().parents[1]
_UPLOAD_DIR = _REPO_ROOT / "data" / "raw_pdf"

_REQUIRED_EMBEDDING_ENV = (
    "AZURE_OPENAI_EMBEDDING_DEPLOYMENT",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_API_VERSION",
)
_REQUIRED_SEARCH_ENV = (
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_API_KEY",
    "AZURE_SEARCH_INDEX_NAME",
)


class UploadResponse(BaseModel):
    """Result of an upload + ingestion request."""

    message: str
    file_name: str
    chunks_ingested: int


def _require_env(names: tuple[str, ...]) -> dict[str, str]:
    settings = {name: os.getenv(name) or "" for name in names}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing environment settings: "
            + ", ".join(missing)
            + ". Set them in .env or the environment."
        )
    return settings


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    """Build the Azure OpenAI embedding model once per process."""
    settings = _require_env(_REQUIRED_EMBEDDING_ENV)
    return AzureOpenAIEmbeddings(
        azure_deployment=settings["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"],
        azure_endpoint=settings["AZURE_OPENAI_ENDPOINT"],
        api_key=settings["AZURE_OPENAI_API_KEY"],
        api_version=settings["AZURE_OPENAI_API_VERSION"],
    )


@lru_cache(maxsize=1)
def get_vector_store() -> BaseVectorStore:
    """Build the Azure AI Search vector store once per process."""
    settings = _require_env(_REQUIRED_SEARCH_ENV)
    return AzureAISearchVectorStore(
        endpoint=settings["AZURE_SEARCH_ENDPOINT"],
        api_key=settings["AZURE_SEARCH_API_KEY"],
        index_name=settings["AZURE_SEARCH_INDEX_NAME"],
    )


def get_ingester() -> BaseIngester:
    """Return the PDF ingester."""
    return PdfIngester()


def _save_upload(upload: UploadFile, destination: Path) -> None:
    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    ingester: BaseIngester = Depends(get_ingester),
    embeddings: Embeddings = Depends(get_embeddings),
    vector_store: BaseVectorStore = Depends(get_vector_store),
) -> UploadResponse:
    """Save an uploaded PDF and ingest it into the vector store."""
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    file_path = _UPLOAD_DIR / filename

    try:
        await run_in_threadpool(_save_upload, file, file_path)
        chunks = await run_in_threadpool(
            ingester.ingest_document,
            str(file_path),
            embeddings,
            vector_store,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to ingest uploaded file %s", filename)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to ingest {filename}",
        ) from exc
    finally:
        await file.close()

    return UploadResponse(
        message="Document uploaded successfully",
        file_name=filename,
        chunks_ingested=chunks,
    )
