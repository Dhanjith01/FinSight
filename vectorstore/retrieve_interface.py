"""Interface for the vector store retrieval layer.

Concrete retrievers implement this contract to search uploaded chunks with
optional company and year filters.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["BaseRetriever"]


class BaseRetriever(ABC):
    """Contract every retriever implementation must satisfy."""

    @abstractmethod
    def invoke(
        self,
        query: str,
        company: str | None = None,
        year: int | None = None,
        top_k: int = 20
    ) -> list:
        """Retrieve the chunks most relevant to ``query``.

        Args:
            query: Natural-language search query.
            company: Optional company filter.
            year: Optional year filter.
            top_k: Maximum number of results to return.

        Returns:
            The list of retrieved results.
        """
