"""Interface for the document chunking layer.

Concrete chunkers (markdown splitters, recursive text splitters, ...) implement
this contract. This module defines only the interface; no document or chunk
classes are declared here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langchain_core.documents import Document

__all__ = ["BaseChunker"]


class BaseChunker(ABC):
    """Contract every chunker implementation must satisfy."""

    @abstractmethod
    def read_file(self, file_path: str) -> str:
        """Read a file from disk and return its text content.

        Args:
            file_path: Path to the file to read.

        Returns:
            The decoded text content of the file.
        """

    @abstractmethod
    def chunk_file(self, file_path: str) -> list[Document]:
        """Split a file into chunks suitable for embedding.

        Implementations typically call ``read_file`` and then split the text.

        Args:
            file_path: Path to the file to chunk.

        Returns:
            The list of chunks produced from the file.
        """
