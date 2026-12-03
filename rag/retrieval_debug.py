"""Debug helper for inspecting Azure AI Search results.

Usage:
    python -m rag.retrieval_debug "your query"
    python -m rag.retrieval_debug "your query" --company Apple --year 2024
"""

from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

load_dotenv()

from vectorstore.retrieve.azure_ai_search_retriever import (
    AzureAISearchRetriever,
)
from vectorstore.store.azure_ai_search_vector_store import (
    AzureAISearchVectorStore,
)

_REQUIRED_ENV = (
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_API_KEY",
    "AZURE_SEARCH_INDEX_NAME",
)


def _build_retriever() -> AzureAISearchRetriever:
    settings = {name: os.getenv(name) or "" for name in _REQUIRED_ENV}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing Azure AI Search settings: "
            + ", ".join(missing)
            + ". Set them in .env or the environment."
        )

    store = AzureAISearchVectorStore(
        endpoint=settings["AZURE_SEARCH_ENDPOINT"],
        api_key=settings["AZURE_SEARCH_API_KEY"],
        index_name=settings["AZURE_SEARCH_INDEX_NAME"],
    )
    return AzureAISearchRetriever(client=store.client)


def search_vectorstore(
    query: str,
    top: int = 5,
    company: str | None = None,
    year: int | None = None,
) -> list:
    """Print search hits and return the raw result list."""
    retriever = _build_retriever()
    results = retriever.invoke(
        query=query,
        company=company,
        year=year,
        top_k=top,
    )

    print(f"Query: {query!r}")
    print(f"Company: {company!r}")
    print(f"Year: {year!r}")
    print(f"Top: {top}")
    print(f"Results: {len(results)}\n")

    for idx, result in enumerate(results, start=1):
        content = getattr(result, "page_content", "")
        snippet = (
            content.strip().replace("\n", " ")
            if isinstance(content, str)
            else "<no content>"
        )
        if len(snippet) > 350:
            snippet = snippet[:350].rstrip() + "..."

        print(f"Result {idx}")
        print(f"  content snippet: {snippet}")
        print("  " + "-" * 60)

    if not results:
        print(
            "No results returned. Verify your index contents or try a "
            "different query."
        )

    return results


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect Azure AI Search results for a query."
    )
    parser.add_argument("query", nargs="+", help="Search query.")
    parser.add_argument("--top", type=int, default=5, help="Number of hits.")
    parser.add_argument("--company", default=None, help="Company filter.")
    parser.add_argument("--year", type=int, default=None, help="Year filter.")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    search_vectorstore(
        query=" ".join(args.query),
        top=args.top,
        company=args.company,
        year=args.year,
    )


if __name__ == "__main__":
    main()
