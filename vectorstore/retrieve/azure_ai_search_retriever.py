"""Azure AI Search retriever implementation.

Implements :class:`vectorstore.retrieve.retrieve_interface.BaseRetriever` with a thin
wrapper around an Azure Search client.
"""

from __future__ import annotations

from types import SimpleNamespace

from vectorstore.retrieve.retrieve_interface import BaseRetriever

__all__ = ["AzureAISearchRetriever"]


class AzureAISearchRetriever(BaseRetriever):
    """Retrieve relevant chunks from Azure AI Search.

    Mirrors the Retriever used in the RAG extractor.
    """

    def __init__(self, client):
        self.client = client

    def invoke(
        self,
        query: str,
        company: str | None = None,
        year: int | None = None,
        top_k: int = 20
    ) -> list:
        """Retrieve relevant chunks from Azure AI Search.

        Returns a list of SimpleNamespace objects with `page_content`.
        """
        filter_expr = None
        if company and year:
            filter_expr = (
                f"company eq '{company}' "
                f"and year eq '{year}'"
            )
        results = (
            self.client.search(
                search_text=query,
                top=top_k,
                filter=filter_expr
            )
            if filter_expr
            else self.client.search(
                search_text=query,
                top=top_k
            )
        )
        documents = []
        for result in results:
            content = result.get("content", "")
            documents.append(SimpleNamespace(page_content=content))
        return documents
