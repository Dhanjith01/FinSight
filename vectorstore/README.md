# Vector store

This folder is the storage and retrieval layer for the RAG pipeline. It takes
chunks produced by `ingestion/`, embeds them into Azure AI Search, and provides
a retriever for querying that index.

Three contracts, each with one Azure AI Search implementation:

1. **Index management** — create the Azure index and its vector configuration.
2. **Storage** — upload chunks plus metadata to the index.
3. **Retrieval** — search the index with optional company/year filters.

## Directory layout

```
vectorstore/
├── index/
│   ├── index_interface.py             # BaseIndexManager — index creation contract
│   └── azure_ai_search_index_manager.py # AzureAISearchIndexManager
├── store/
│   ├── store_interface.py             # BaseVectorStore — upload contract
│   └── azure_ai_search_vector_store.py  # AzureAISearchVectorStore
└── retrieve/
    ├── retrieve_interface.py          # BaseRetriever — retrieval contract
    └── azure_ai_search_retriever.py   # AzureAISearchRetriever
```

## Usage

```python
from ingestion.chunker.semantic_chunker import SemanticMarkdownChunker
from langchain_huggingface import HuggingFaceEmbeddings
from vectorstore.index.azure_ai_search_index_manager import AzureAISearchIndexManager
from vectorstore.retrieve.azure_ai_search_retriever import AzureAISearchRetriever
from vectorstore.store.azure_ai_search_vector_store import AzureAISearchVectorStore

AzureAISearchIndexManager().create_index(
    endpoint="https://<service>.search.windows.net",
    api_key="<admin-key>",
    index_name="chunks",
    embedding_dimensions=384,  # all-MiniLM-L6-v2; use 1536 for ada-002
)

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

store = AzureAISearchVectorStore(
    endpoint="https://<service>.search.windows.net",
    api_key="<admin-key>",
    index_name="chunks",
)

chunker = SemanticMarkdownChunker(embeddings=embeddings)
chunks = chunker.chunk_file("data/markdown/2024_Apple.md")

store.upload_chunks(
    chunks=chunks,
    embeddings=embeddings,
    company="Apple",
    year="2024",
    source_file="2024_Apple.pdf",
)

retriever = AzureAISearchRetriever(client=store.client)
results = retriever.invoke("What was total revenue?", company="Apple", year=2024, top_k=5)

for result in results:
    print(result.page_content)
```

## Interfaces

### `index/index_interface.py` — `BaseIndexManager`

| Method | Signature | Returns |
| --- | --- | --- |
| `create_index` | `(endpoint: str, api_key: str, index_name: str, embedding_dimensions: int = 1536)` | `None` |

### `store/store_interface.py` — `BaseVectorStore`

| Method | Signature | Returns |
| --- | --- | --- |
| `upload_chunks` | `(chunks, embeddings, company: str, year: str, source_file: str)` | `None` |

`chunks` and `embeddings` are intentionally untyped, so any chunk objects with a
`page_content` attribute and any embedding model with `embed_query()` work.

### `retrieve/retrieve_interface.py` — `BaseRetriever`

| Method | Signature | Returns |
| --- | --- | --- |
| `invoke` | `(query, company=None, year=None, top_k=20)` | `list` |

Results are untyped in the contract; the Azure implementation returns
`SimpleNamespace` objects with a `page_content` attribute, so they are drop-in
compatible with LangChain-style consumers.

## Implementations

### `AzureAISearchIndexManager`

Creates the index used by `AzureAISearchVectorStore` via
`SearchIndexClient.create_or_update_index()`. The schema has `id` (string key),
filterable `company`, `year` and `source_file` string fields, a searchable
`content` field, and a `content_vector` field of
`Collection(Edm.Single)` using the `vector-profile` / `hnsw-config` HNSW
configuration. `embedding_dimensions` must match the embedding model used for
uploads.

### `AzureAISearchVectorStore`

Wraps `azure.search.documents.SearchClient` and writes one document per chunk:

| Field | Value |
| --- | --- |
| `id` | random UUID (a new id on every upload) |
| `company` | supplied company |
| `year` | supplied year |
| `source_file` | supplied source file |
| `content` | `chunk.page_content` |
| `content_vector` | `embeddings.embed_query(chunk.page_content)` |

It then calls `client.upload_documents(...)` and prints
`Uploaded <n>/<total> chunks.` based on the per-item `succeeded` flags.

The index is created by `AzureAISearchIndexManager` (see above); it must exist
before the first upload. The `content_vector` dimension must match the embedding
model (for example 384 for `all-MiniLM-L6-v2`, 1536 for
`text-embedding-ada-002`).

### `AzureAISearchRetriever`

Takes an existing `SearchClient` (usually `store.client`) and calls
`client.search(...)`:

- `company` **and** `year` provided → filter
  `company eq '<company>' and year eq '<year>'`
- otherwise → no filter
- each hit's `content` becomes `SimpleNamespace(page_content=...)`

Note that the filter is only applied when both filters are supplied; passing
just one ignores it. The `year` filter quotes the integer, matching how
`upload_chunks` stores `year` as a string.

## Relationship to `ingestion/`

```
ingestion/                      vectorstore/
  PDFToMarkdownConverter          AzureAISearchVectorStore.upload_chunks()
        │                                   ▲
        ▼                                   │
  SemanticMarkdownChunker  ── chunks ───────┘
        │
        ▼
  list[Document]                AzureAISearchRetriever.invoke() ──► RAG extractor
```

`ingestion/pdf_ingester.py` will eventually orchestrate conversion, chunking and
upload through these contracts.

## Dependencies

| Package | Used by |
| --- | --- |
| `azure-search-documents` | `SearchClient` / `SearchIndexClient` (all implementations) |
| `azure-core` | `AzureKeyCredential` |

Embeddings are not provided by this folder. Supply any model exposing
`embed_query()` — Azure OpenAI in production, a local sentence-transformer for
development. See the repository `requirements.txt` for pins.

## Limitations / next steps

1. **Index management** — `create_or_update_index` updates the schema on
   re-run but does not clear existing documents; there is no delete/reset path.
2. **Vector search** — the retriever currently issues keyword (`search_text`)
   queries and does not use `content_vector`; switch to a `VectorizableTextQuery`
   for true semantic retrieval.
3. **Filtering** — company and year must be supplied together; single-filter
   queries silently search without filters.
4. **Idempotency** — every upload generates new UUIDs, so re-ingesting a file
   duplicates chunks; consider deterministic ids or delete-before-upload.
5. **Batching** — Azure accepts at most 1000 documents per upload request; large
   files should be uploaded in batches.
6. **Error handling / logging** — failures are only summarised via `print`.
