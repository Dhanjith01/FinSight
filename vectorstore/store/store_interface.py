"""Interface for the vector store layer.

Concrete vector stores (Chroma, FAISS, pgvector, ...) implement this contract.
This module defines only the interface; no vector store or embedding classes
are declared here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

__all__ = ["BaseVectorStore"]


class BaseVectorStore(ABC):
    """Contract every vector store implementation must satisfy."""

    @abstractmethod
    def upload_chunks(
        self,
        chunks,
        embeddings,
        company: str,
        year: str,
        source_file: str,
    ) -> None:
        """Upload chunks to the vector store.

        Implementations typically embed the chunks with ``embeddings`` and
        persist them along with metadata derived from the provided arguments
        (for example company, year and source file).

        Args:
            chunks: Chunked documents to upload.
            embeddings: Embedding model used to vectorise the chunks.
            company: Company the document belongs to.
            year: Year associated with the document.
            source_file: Source file name or path the chunks came from.

        Returns:
            None
        """
