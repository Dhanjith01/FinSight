"""Azure AI Search index management implementation.

Implements :class:`vectorstore.index.index_interface.BaseIndexManager` by creating
(or updating) an Azure AI Search index with metadata and vector fields.
"""

from __future__ import annotations

import os

from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)

from vectorstore.index.index_interface import BaseIndexManager

__all__ = ["AzureAISearchIndexManager"]


class AzureAISearchIndexManager(BaseIndexManager):
    """Create indexes for the Azure AI Search vector store."""

    def create_index(
        self,
        endpoint: str,
        api_key: str,
        index_name: str,
        embedding_dimensions: int = 1536
    ) -> None:
        """
        Create Azure AI Search index.

        Args:
            endpoint: Azure AI Search endpoint.
            api_key: Azure AI Search API key.
            index_name: Index name.
            embedding_dimensions: Embedding dimensions.
        """
        client = SearchIndexClient(
            endpoint=endpoint,
            credential=AzureKeyCredential(api_key)
        )

        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SimpleField(name="company", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="year", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="source_file", type=SearchFieldDataType.String, filterable=True),
            SearchField(name="content", type=SearchFieldDataType.String, searchable=True),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                vector_search_dimensions=embedding_dimensions,
                vector_search_profile_name="vector-profile"
            )
        ]

        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(name="hnsw-config")
            ],
            profiles=[
                VectorSearchProfile(
                    name="vector-profile",
                    algorithm_configuration_name="hnsw-config"
                )
            ]
        )

        index = SearchIndex(
            name=index_name,
            fields=fields,
            vector_search=vector_search
        )

        client.create_or_update_index(index)

        print(f"Index '{index_name}' created successfully.")


if __name__ == "__main__":
    endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
    api_key = os.getenv("AZURE_SEARCH_API_KEY")
    index_name = os.getenv("AZURE_SEARCH_INDEX_NAME")

    if not endpoint or not api_key or not index_name:
        raise RuntimeError(
            "Missing Azure AI Search settings. Set AZURE_SEARCH_ENDPOINT, "
            "AZURE_SEARCH_API_KEY and AZURE_SEARCH_INDEX_NAME in .env."
        )

    AzureAISearchIndexManager().create_index(
        endpoint=endpoint,
        api_key=api_key,
        index_name=index_name,
        embedding_dimensions=int(os.getenv("AZURE_SEARCH_EMBEDDING_DIMENSIONS", "1536"))
    )
