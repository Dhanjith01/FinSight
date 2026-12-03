# Ingestion

This folder turns raw PDFs into embedded chunks ready for a vector store. It is
organised as three independent layers, each with an abstract interface and one
concrete implementation:

1. **Conversion** — PDF → Markdown.
2. **Chunking** — Markdown → semantically split `Document` chunks.
3. **Orchestration** — PDF → chunks → embeddings → vector store.

## Directory layout

```
ingestion/
├── interface.py                 # BaseIngester — top-level ingestion contract
├── pdf_ingester.py              # PdfIngester — orchestrator + metric extraction
├── pdf_converter/
│   ├── interface.py             # BasePdfConverter
│   └── pdf_converter.py         # PDFToMarkdownConverter
└── chunker/
    ├── interface.py             # BaseChunker
    └── semantic_chunker.py      # SemanticMarkdownChunker
```

## Pipeline

```
data/raw_pdf/*.pdf
        │   PDFToMarkdownConverter.convert_pdf()
        ▼
data/markdown/<stem>.md
        │   SemanticMarkdownChunker.chunk_file()
        ▼
list[langchain_core.documents.Document]
        │   AzureAISearchVectorStore.upload_chunks()
        ▼
Azure AI Search index
        │   FinancialMetricsExtractor.extract()
        ▼
FinancialMetrics ──► database.save_metrics()   (when company + year exist)
```

## Interfaces

Each layer is defined as an `ABC` in its own `interface.py`. Interfaces keep
dependencies out of their signatures where possible, and `__main__` blocks
resolve the repository root from `Path(__file__).resolve().parents[...]` so the
demo scripts work regardless of the current working directory.

### `interface.py` — `BaseIngester`

| Method | Signature | Returns |
| --- | --- | --- |
| `ingest_document` | `(pdf_path: str, embeddings: Any, vector_store: Any)` | chunks written (`int`) |
| `ingest_directory` | `(input_dir: str)` | total chunks written (`int`) |

`embeddings` and `vector_store` are deliberately untyped (`Any`). Their concrete
classes are intentionally **not** defined in this folder yet; implementations
receive them from callers.

Because `ingest_directory` only receives a directory, a concrete implementation
must resolve embeddings/vector store itself, typically via its constructor:

```python
class PdfIngester(BaseIngester):
    def __init__(self, embeddings, vector_store):
        self._embeddings = embeddings
        self._vector_store = vector_store
```

### `pdf_converter/interface.py` — `BasePdfConverter`

| Method | Signature | Returns |
| --- | --- | --- |
| `convert_pdf` | `(pdf_path: str, output_dir: str)` | generated file path (`str`) |
| `convert_directory` | `(input_dir: str, output_dir: str)` | generated file paths (`list[str]`) |

### `chunker/interface.py` — `BaseChunker`

| Method | Signature | Returns |
| --- | --- | --- |
| `read_file` | `(file_path: str)` | file contents (`str`) |
| `chunk_file` | `(file_path: str)` | chunks (`list[Document]`) |

`Document` is imported from `langchain_core.documents` only under
`TYPE_CHECKING`, so the interface module itself has no runtime LangChain
dependency.

## Implementations

### `PDFToMarkdownConverter` (`pdf_converter/pdf_converter.py`)

Uses `pymupdf4llm.to_markdown()` to convert a PDF to Markdown and writes
`<pdf-stem>.md` into the output directory (creating it if needed). Raises
`FileNotFoundError` when the source PDF is missing.

```python
from ingestion.pdf_converter.pdf_converter import PDFToMarkdownConverter

converter = PDFToMarkdownConverter()
markdown_files = converter.convert_directory(
    input_dir="data/raw_pdf",
    output_dir="data/markdown",
)
```

### `SemanticMarkdownChunker` (`chunker/semantic_chunker.py`)

Reads a Markdown file and splits it with LangChain's `SemanticChunker`
(`breakpoint_threshold_type="percentile"`), which uses embeddings to find
semantic boundaries instead of fixed-size windows.

The embedding model is injected through the constructor because the
`chunk_file` contract only takes a file path:

```python
from langchain_huggingface import HuggingFaceEmbeddings
from ingestion.chunker.semantic_chunker import SemanticMarkdownChunker

chunker = SemanticMarkdownChunker(
    embeddings=HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
)
chunks = chunker.chunk_file("data/markdown/2024_Apple.md")
```

Any LangChain-compatible embedding model works here, including
`AzureOpenAIEmbeddings` for production and a free local sentence-transformer
for development.

### `PdfIngester` (`pdf_ingester.py`)

Implementation of `BaseIngester`. Each document follows the full pipeline:

1. `parse_company_year()` derives `(company, year)` from the filename. It
   supports `2024_Apple.pdf` and `2024_AnnualReport_Apple.pdf` (year first,
   company last), `Apple_2024.pdf` (company first, year second) and falls back
   to the whole stem with an empty year.
2. `PDFToMarkdownConverter.convert_pdf()` writes `data/markdown/<stem>.md`.
3. `SemanticMarkdownChunker.chunk_file()` splits it into semantic chunks.
4. `AzureAISearchVectorStore.upload_chunks()` writes the chunks with
   `company`, `year` and `source_file` metadata.
5. `FinancialMetricsExtractor.extract()` retrieves the freshly indexed chunks
   and extracts `FinancialMetrics`.
6. `database.save_metrics.save_metrics()` persists the result, but only when
   both a company and an integer year were parsed. The import is lazy, so a
   missing `database/` package logs a warning instead of failing ingestion.

`ingest_document()` returns the number of chunks written. It receives
`embeddings` and `vector_store` from the caller, while `ingest_directory()`
builds both from the environment (after `load_dotenv()`) and sums the per-file
chunk counts:

| Variable | Purpose |
| --- | --- |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | Embedding deployment name |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI resource endpoint |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI key |
| `AZURE_OPENAI_API_VERSION` | Azure OpenAI API version |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search endpoint |
| `AZURE_SEARCH_API_KEY` | Azure AI Search key |
| `AZURE_SEARCH_INDEX_NAME` | Target index |

```python
from ingestion.pdf_ingester import PdfIngester

# Builds embeddings/vector store from the environment.
PdfIngester().ingest_directory("data/raw_pdf")
```

The extraction step imports `rag/`, `llm/` and `database/`, so ingestion now
depends on the application layers at call time (the imports are deferred to
keep this module importable on its own).

## Running the demo scripts

Run as modules from the repository root so the `ingestion` package is
importable:

```powershell
.\.venv\python.exe -m ingestion.pdf_converter.pdf_converter
.\.venv\python.exe -m ingestion.chunker.semantic_chunker
.\.venv\python.exe -m ingestion.pdf_ingester
```

- The converter writes to `data/markdown/` from `data/raw_pdf/`.
- The ingester scans `data/raw_pdf/`, then converts, chunks, uploads, extracts
  metrics and persists them. It therefore needs the Azure OpenAI and Azure AI
  Search settings above, plus whatever `database/` uses for PostgreSQL.
- The chunker demo chunks `data/markdown/2024_Apple.md` and prints the first
  three chunks.
- The first chunker run downloads `all-MiniLM-L6-v2` (~90 MB) into
  `C:\Users\<user>\.cache\huggingface`; later runs are fast.
- The demo forces UTF-8 stdout because 10-K documents contain glyphs (☐, ☒) the
  Windows console cannot encode in cp1252.

## Dependencies

| Package | Used by |
| --- | --- |
| `pymupdf4llm` | `PDFToMarkdownConverter` |
| `langchain-core` | `Document` / `Embeddings` types, chunker |
| `langchain-experimental` | `SemanticChunker` |
| `langchain-huggingface` | free `HuggingFaceEmbeddings` demo |
| `sentence-transformers` | local embedding model (via `langchain-huggingface`) |
| `langchain-openai` | `AzureOpenAIEmbeddings` in `ingest_directory()` |
| `python-dotenv` | `load_dotenv()` in `ingest_directory()` |

See the repository `requirements.txt` for pins. The demo also pulls in
`torch`/`transformers` transitively.

## Status and next steps

| Layer | Interface | Implementation | Status |
| --- | --- | --- | --- |
| PDF conversion | `BasePdfConverter` | `PDFToMarkdownConverter` | Working |
| Chunking | `BaseChunker` | `SemanticMarkdownChunker` | Working |
| Orchestration | `BaseIngester` | `PdfIngester` | Working |

Next steps:

1. Add a concrete embeddings/vector store layer outside this folder (or inject
   one), then type the `Any` parameters.
2. Consider replacing `SemanticChunker`; `langchain-experimental` is being
   sunset and emits a `DeprecationWarning` on import.
3. Add tests and persistent ingestion metadata (source path, page numbers) to
   each chunk.
4. Make metric extraction optional/configurable and decide whether a failed
   extraction should abort an `ingest_directory()` batch.
