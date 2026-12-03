"""Extract financial metrics for a company and/or year using RAG.

Usage:
    python -m rag.main --company Apple --year 2024
    python -m rag.main --company Apple
    python -m rag.main --year 2024
    python -m rag.main
"""

from __future__ import annotations

import argparse
import logging
import os

from dotenv import load_dotenv

load_dotenv()

from llm.client.azure_openai_client import AzureOpenAIClient
from llm.completion import StructuredCompletion
from llm.parser.pydantic_parser import PydanticParser
from rag.extractor import FinancialMetricsExtractor
from rag.prompts.financial_extraction_prompt import FinancialExtractionPrompt
from vectorstore.retrieve.azure_ai_search_retriever import AzureAISearchRetriever
from vectorstore.store.azure_ai_search_vector_store import (
    AzureAISearchVectorStore,
)

logger = logging.getLogger(__name__)

_REQUIRED_SEARCH_ENV = (
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_API_KEY",
    "AZURE_SEARCH_INDEX_NAME",
)


def _search_settings() -> dict[str, str]:
    settings = {name: os.getenv(name) or "" for name in _REQUIRED_SEARCH_ENV}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing Azure AI Search settings: "
            + ", ".join(missing)
            + ". Set them in .env or the environment."
        )
    return settings


def build_extractor() -> FinancialMetricsExtractor:
    """Wire Azure AI Search, Azure OpenAI and the RAG pipeline together."""
    settings = _search_settings()

    store = AzureAISearchVectorStore(
        endpoint=settings["AZURE_SEARCH_ENDPOINT"],
        api_key=settings["AZURE_SEARCH_API_KEY"],
        index_name=settings["AZURE_SEARCH_INDEX_NAME"],
    )
    retriever = AzureAISearchRetriever(client=store.client)

    prompt = FinancialExtractionPrompt()
    completion = StructuredCompletion(
        client=AzureOpenAIClient(),
        prompt=prompt,
        parser=PydanticParser(),
    )

    return FinancialMetricsExtractor(
        retriever=retriever,
        completion=completion,
        prompt=prompt,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract financial metrics via Azure AI Search + Azure OpenAI."
    )
    parser.add_argument(
        "--company",
        default=None,
        help="Company filter (optional).",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=None,
        help="Fiscal year filter (optional).",
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    args = _parse_args()

    extractor = build_extractor()
    results = extractor.extract(company=args.company, year=args.year)

    label = " ".join(
        part
        for part in (
            args.company,
            str(args.year) if args.year is not None else None,
        )
        if part
    )
    print(f"\nExtracted KPIs for {label or 'the retrieved context'}\n")

    for key, value in results.items():
        print(f"{key}:")
        print(value)
        print("-" * 80)

    if args.company and args.year is not None:
        try:
            from database.save_metrics import save_metrics
        except ImportError:
            logger.warning(
                "database.save_metrics is not available; skipping persistence."
            )
        else:
            save_metrics(
                company=args.company,
                year=args.year,
                metrics=results,
            )
    else:
        logger.info(
            "Skipping persistence: both --company and --year are required."
        )


if __name__ == "__main__":
    main()
