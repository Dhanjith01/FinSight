"""Interface for the document ingestion layer.

Concrete ingesters (PDF parsing, chunking, embedding, storing) implement this
contract. The ``embeddings`` and ``vector_store`` collaborators are passed in
as plain objects: their concrete classes are defined elsewhere, so this module
only dictates the shape of the ingestion entry points.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

__all__ = ["BaseIngester"]


class BaseIngester(ABC):
    """Contract every ingestion implementation must satisfy."""

    @abstractmethod
    def ingest_document(
        self,
        pdf_path: str,
        embeddings: Any,
        vector_store: Any,
    ) -> int:
        """Ingest a single PDF file.

        Load the PDF, split it into chunks, embed the chunks with
        ``embeddings`` and write them to ``vector_store`` along with metadata
        such as the source path and page number.

        Args:
            pdf_path: Path to the PDF file to ingest.
            embeddings: Embedding model used to vectorise the chunks.
            vector_store: Destination store for the embedded chunks.

        Returns:
            Number of chunks written to the vector store.
        """

    @abstractmethod
    def ingest_directory(self, input_dir: str) -> int:
        """Ingest every PDF found in ``input_dir``.

        Implementations typically iterate the directory and delegate each file
        to ``ingest_document``. Because this method receives only the
        directory, the embeddings and vector store must be resolved by the
        implementation itself (for example via the constructor).

        Args:
            input_dir: Directory to scan for PDF files.

        Returns:
            Total number of chunks written to the vector store.
        """
