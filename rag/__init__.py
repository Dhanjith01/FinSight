"""RAG application layer.

Retrieval-augmented pipelines built on top of ``llm/`` and ``vectorstore/``.
Kept separate from ``llm/`` so plain chat and RAG chat can choose their own
pipelines at a higher routing layer.
"""
