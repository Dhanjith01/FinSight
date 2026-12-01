"""Concrete ingestion implementation.

Implements :class:`ingestion.interface.BaseIngester`. The method bodies are
intentionally left blank and will be filled in as the PDF loading, chunking,
embedding and storage steps are built out.
"""

from __future__ import annotations

from typing import Any

from ingestion.interface import BaseIngester

__all__ = ["PdfIngester"]


class PdfIngester(BaseIngester):
    """PDF implementation of the ingestion interface."""

    def ingest_document(
        self,
        pdf_path: str,
        embeddings: Any,
        vector_store: Any,
    ) -> int:
        """Ingest a single PDF file."""
        pass

    def ingest_directory(self, input_dir: str) -> int:
        """Ingest every PDF found in ``input_dir``."""
        pass
