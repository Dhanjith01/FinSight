"""Concrete PDF ingestion implementation.

Implements :class:`ingestion.interface.BaseIngester` by composing the PDF
converter, semantic chunker, embedding model and vector store. After the chunks
are uploaded, the freshly indexed data is passed through the RAG extractor and
the resulting metrics are optionally persisted to PostgreSQL.

Per-document pipeline::

    PDF -> Markdown -> chunks -> Azure AI Search -> metrics -> PostgreSQL
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from ingestion.chunker.semantic_chunker import SemanticMarkdownChunker
from ingestion.interface import BaseIngester
from ingestion.pdf_converter.pdf_converter import PDFToMarkdownConverter
from vectorstore.store.azure_ai_search_vector_store import (
    AzureAISearchVectorStore,
)

__all__ = ["PdfIngester", "parse_company_year"]

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_MARKDOWN_DIR = _REPO_ROOT / "data" / "markdown"
_DEFAULT_INPUT_DIR = _REPO_ROOT / "data" / "raw_pdf"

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


def parse_company_year(pdf_file: Path) -> tuple[str, str]:
    """Parse company and year from a PDF filename.

    Supports names like ``2024_Apple.pdf`` and
    ``2024_AnnualReport_Apple.pdf``.

    Args:
        pdf_file: Path to the PDF file.

    Returns:
        Tuple of ``(company, year)``. ``year`` is ``""`` when it cannot be
        determined from the filename.
    """
    stem = pdf_file.stem
    parts = stem.split("_")

    if parts and parts[0].isdigit():
        year = parts[0]
        company = parts[-1]
    elif len(parts) >= 2:
        company = parts[0]
        year = parts[1]
    else:
        company = stem
        year = ""

    return company, year


def _require_env(names: tuple[str, ...]) -> dict[str, str]:
    """Return the requested environment variables, raising if any are unset."""
    settings = {name: os.getenv(name) or "" for name in names}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing environment settings: "
            + ", ".join(missing)
            + ". Set them in .env or the environment."
        )
    return settings


class PdfIngester(BaseIngester):
    """PDF implementation of the ingestion interface."""

    def ingest_document(
        self,
        pdf_path: str,
        embeddings: Any,
        vector_store: Any,
    ) -> int:
        """Ingest a single PDF file.

        Converts the PDF to Markdown, splits it into semantic chunks, uploads
        the chunks to ``vector_store``, then extracts and optionally persists
        financial metrics.

        Args:
            pdf_path: Path to the PDF file to ingest.
            embeddings: Embedding model used to vectorise the chunks.
            vector_store: Destination store for the embedded chunks.

        Returns:
            Number of chunks written to the vector store.
        """
        pdf_file = Path(pdf_path)
        company, year = parse_company_year(pdf_file)
        year_value = int(year) if year.isdigit() else None

        print(
            f"Ingesting {pdf_file.name} as "
            f"company={company!r}, year={year!r}"
        )

        converter = PDFToMarkdownConverter()
        markdown_file = converter.convert_pdf(
            pdf_path=str(pdf_file),
            output_dir=str(_DEFAULT_MARKDOWN_DIR),
        )

        chunker = SemanticMarkdownChunker(embeddings=embeddings)
        chunks = chunker.chunk_file(markdown_file)

        print(f"Generated {len(chunks)} chunks for {pdf_file.name}")

        vector_store.upload_chunks(
            chunks=chunks,
            embeddings=embeddings,
            company=company,
            year=year,
            source_file=pdf_file.name,
        )

        self._extract_and_persist(
            vector_store=vector_store,
            company=company,
            year=year_value,
        )

        return len(chunks)

    def ingest_directory(self, input_dir: str) -> int:
        """Ingest every PDF found in ``input_dir``.

        Builds the Azure OpenAI embedding model and the Azure AI Search vector
        store from environment variables, then delegates each PDF to
        :meth:`ingest_document`.

        Args:
            input_dir: Directory to scan for PDF files.

        Returns:
            Total number of chunks written to the vector store.
        """
        # Imported lazily so importing this module does not require the Azure
        # OpenAI client stack.
        from dotenv import load_dotenv
        from langchain_openai import AzureOpenAIEmbeddings

        load_dotenv()

        embedding_settings = _require_env(_REQUIRED_EMBEDDING_ENV)
        search_settings = _require_env(_REQUIRED_SEARCH_ENV)

        embeddings = AzureOpenAIEmbeddings(
            azure_deployment=embedding_settings[
                "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
            ],
            azure_endpoint=embedding_settings["AZURE_OPENAI_ENDPOINT"],
            api_key=embedding_settings["AZURE_OPENAI_API_KEY"],
            api_version=embedding_settings["AZURE_OPENAI_API_VERSION"],
        )

        vector_store = AzureAISearchVectorStore(
            endpoint=search_settings["AZURE_SEARCH_ENDPOINT"],
            api_key=search_settings["AZURE_SEARCH_API_KEY"],
            index_name=search_settings["AZURE_SEARCH_INDEX_NAME"],
        )

        pdf_files = sorted(Path(input_dir).glob("*.pdf"))

        print(f"Found {len(pdf_files)} PDF(s)")

        total_chunks = 0
        for pdf_file in pdf_files:
            total_chunks += self.ingest_document(
                pdf_path=str(pdf_file),
                embeddings=embeddings,
                vector_store=vector_store,
            )

        return total_chunks

    def _extract_and_persist(
        self,
        vector_store: Any,
        company: str,
        year: int | None,
    ) -> None:
        """Extract metrics from the indexed chunks and persist them.

        Persistence requires both a company and an integer year; otherwise the
        extraction still runs but the database write is skipped.
        """
        # Imported lazily to keep the ingestion layer importable on its own and
        # to avoid a module-level dependency on the RAG application layer.
        from llm.client.azure_openai_client import AzureOpenAIClient
        from llm.completion import StructuredCompletion
        from llm.parser.pydantic_parser import PydanticParser
        from rag.extractor import FinancialMetricsExtractor
        from rag.prompts.financial_extraction_prompt import (
            FinancialExtractionPrompt,
        )
        from vectorstore.retrieve.azure_ai_search_retriever import (
            AzureAISearchRetriever,
        )

        prompt = FinancialExtractionPrompt()
        extractor = FinancialMetricsExtractor(
            retriever=AzureAISearchRetriever(client=vector_store.client),
            completion=StructuredCompletion(
                client=AzureOpenAIClient(),
                prompt=prompt,
                parser=PydanticParser(),
            ),
            prompt=prompt,
        )

        metrics = extractor.extract(company=company, year=year)

        if not company or year is None:
            logger.info(
                "Skipping persistence for %r %r: both company and year are "
                "required.",
                company,
                year,
            )
            return

        try:
            from database.save_metrics import save_metrics
        except ImportError:
            logger.warning(
                "database.save_metrics is not available; skipping persistence."
            )
            return

        save_metrics(company=company, year=year, metrics=metrics)


if __name__ == "__main__":
    PdfIngester().ingest_directory(str(_DEFAULT_INPUT_DIR))
