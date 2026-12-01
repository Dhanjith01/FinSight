"""Semantic Markdown chunker.

Implements :class:`ingestion.chunking.interface.BaseChunker` by splitting
Markdown content on semantic boundaries detected with an embedding model.
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_experimental.text_splitter import SemanticChunker

from ingestion.chunker.interface import BaseChunker

__all__ = ["SemanticMarkdownChunker"]


class SemanticMarkdownChunker(BaseChunker):
    """Generate semantic chunks from Markdown using an embedding model."""

    def __init__(self, embeddings: Embeddings) -> None:
        """
        Args:
            embeddings: Embedding model used by the semantic splitter
                (for example, an Azure OpenAI embedding model).
        """
        self._embeddings = embeddings

    def read_file(self, file_path: str) -> str:
        """
        Read markdown content.

        Args:
            file_path: Markdown file path.

        Returns:
            Markdown content.
        """
        return Path(file_path).read_text(encoding="utf-8")

    def chunk_file(self, file_path: str) -> list[Document]:
        """
        Generate semantic chunks from markdown.

        Args:
            file_path: Markdown file path.

        Returns:
            List of semantic chunks.
        """
        markdown_content = self.read_file(file_path)

        splitter = SemanticChunker(
            embeddings=self._embeddings,
            breakpoint_threshold_type="percentile"
        )

        return splitter.create_documents([markdown_content])


if __name__ == "__main__":
    import sys

    from langchain_huggingface import HuggingFaceEmbeddings

    # Financial tables contain glyphs the Windows console cannot encode.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    repo_root = Path(__file__).resolve().parents[2]
    markdown_file = repo_root / "data" / "markdown" / "2024_Apple.md"

    if not markdown_file.exists():
        raise FileNotFoundError(f"Markdown file not found: {markdown_file}")

    chunker = SemanticMarkdownChunker(
        embeddings=HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2"
        )
    )

    chunks = chunker.chunk_file(str(markdown_file))

    print(f"Generated {len(chunks)} chunks\n")

    for index, chunk in enumerate(chunks[:3]):
        print("=" * 80)
        print(f"Chunk {index + 1}")
        print("=" * 80)
        print(chunk.page_content[:1000])
        print()
