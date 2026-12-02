"""Azure AI Search vector store implementation.

Implements :class:`vectorstore.store.store_interface.BaseVectorStore` using an Azure AI
Search index with a vector field for chunk embeddings.
"""

from __future__ import annotations

import uuid

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient

from vectorstore.store.store_interface import BaseVectorStore

__all__ = ["AzureAISearchVectorStore"]


class AzureAISearchVectorStore(BaseVectorStore):
    """Azure AI Search vector store."""

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        index_name: str
    ) -> None:
        self.client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=AzureKeyCredential(api_key)
        )

    def upload_chunks(
        self,
        chunks,
        embeddings,
        company: str,
        year: str,
        source_file: str
    ) -> None:
        """
        Upload chunks to Azure AI Search.
        """
        documents = []

        for chunk in chunks:
            vector = embeddings.embed_query(chunk.page_content)

            documents.append(
                {
                    "id": str(uuid.uuid4()),
                    "company": company,
                    "year": year,
                    "source_file": source_file,
                    "content": chunk.page_content,
                    "content_vector": vector
                }
            )

        result = self.client.upload_documents(documents)

        uploaded = sum(item.succeeded for item in result)

        print(f"Uploaded {uploaded}/{len(documents)} chunks.")
