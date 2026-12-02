"""Interface for vector index management.

Concrete index managers implement this contract to provision the underlying
vector index with the fields and vector configuration their store expects.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["BaseIndexManager"]


class BaseIndexManager(ABC):
    """Contract every index manager implementation must satisfy."""

    @abstractmethod
    def create_index(
        self,
        endpoint: str,
        api_key: str,
        index_name: str,
        embedding_dimensions: int = 1536,
    ) -> None:
        """Create the vector index if it does not already exist.

        Args:
            endpoint: Vector search service endpoint.
            api_key: Vector search service API key.
            index_name: Name of the index to create.
            embedding_dimensions: Dimension of the embedding vectors.
        """
