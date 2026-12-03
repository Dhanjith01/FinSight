"""Retrieval helpers for the RAG pipeline.

Company and year are both optional. The retriever applies whichever filters
are present; only the query wording changes when one or both are missing.
"""

from __future__ import annotations

from vectorstore.retrieve.retrieve_interface import BaseRetriever

__all__ = ["build_retrieval_query", "retrieve_context"]

_BASE_QUERY = (
    "Annual report financial statements, income statement, balance sheet, "
    "cash flow statement, risks, growth drivers, financial performance"
)


def build_retrieval_query(
    company: str | None = None,
    year: int | None = None,
) -> str:
    """Build the broad retrieval query, appending company/year when known."""
    if company and year is not None:
        return f"{_BASE_QUERY} for {company} fiscal year {year}"
    if company:
        return f"{_BASE_QUERY} for {company}"
    if year is not None:
        return f"{_BASE_QUERY} for fiscal year {year}"
    return _BASE_QUERY


def retrieve_context(
    retriever: BaseRetriever,
    company: str | None = None,
    year: int | None = None,
) -> str:
    """Retrieve financial context and join it into a single prompt string."""
    documents = retriever.invoke(
        query=build_retrieval_query(company, year),
        company=company,
        year=year,
        top_k=20,
    )
    return "\n\n".join(doc.page_content for doc in documents)
