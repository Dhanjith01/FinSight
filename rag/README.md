# RAG

Retrieval-augmented pipelines built on `llm/` and `vectorstore/`. Kept separate
from `llm/` so a router (chat/API layer) can send some conversations through
RAG and others straight to the model.

## Directory layout

```
rag/
├── models.py                           # FinancialMetrics
├── prompts/
│   └── financial_extraction_prompt.py  # FinancialExtractionPrompt
├── retrieval.py                        # build_retrieval_query / retrieve_context
├── extractor.py                        # FinancialMetricsExtractor
├── main.py                             # CLI: extract + optional persistence
└── retrieval_debug.py                  # inspect Azure AI Search hits
```

## Pipeline

```
company?, year?
      │
      ▼
build_retrieval_query()  ──►  AzureAISearchRetriever.invoke(top_k=20)
      │                              │
      ▼                              ▼
   {scope}                        context
      └──────────────┬────────────────┘
                     ▼
   FinancialExtractionPrompt → llm.with_structured_output(FinancialMetrics)
                              fallback: llm → PydanticParser
                     │
                     ▼
              FinancialMetrics.model_dump()
```

`FinancialMetricsExtractor.build()` composes it with LCEL:

```python
RunnableLambda(prepare) | completion.build(FinancialMetrics)
```

The generic chain lives in `llm/completion.py`; `rag/` only supplies the
finance-specific prompt and retrieval step.

## Optional company / year

Both filters are optional at every layer:

| `company` | `year` | Search filter | Prompt scope | Query suffix |
| --- | --- | --- | --- | --- |
| — | — | none | empty | none |
| `Apple` | — | `company eq 'Apple'` | `Company: Apple` | `for Apple` |
| — | `2024` | `year eq '2024'` | `Year: 2024` | `for fiscal year 2024` |
| `Apple` | `2024` | both | both lines | `for Apple fiscal year 2024` |

Missing values never render as `None` in the prompt: `FinancialExtractionPrompt.build_scope()`
only emits the lines that are present.

## Usage

```bash
# Both filters
python -m rag.main --company Apple --year 2024

# One filter
python -m rag.main --company Apple
python -m rag.main --year 2024

# No filters (broad search)
python -m rag.main
```

Debug retrieval without calling the LLM:

```bash
python -m rag.retrieval_debug "total revenue" --company Apple --year 2024 --top 5
```

Programmatic use:

```python
from llm.client.azure_openai_client import AzureOpenAIClient
from llm.completion import StructuredCompletion
from llm.parser.pydantic_parser import PydanticParser
from rag.extractor import FinancialMetricsExtractor
from rag.prompts.financial_extraction_prompt import FinancialExtractionPrompt
from vectorstore.retrieve.azure_ai_search_retriever import AzureAISearchRetriever
from vectorstore.store.azure_ai_search_vector_store import AzureAISearchVectorStore

store = AzureAISearchVectorStore(
    endpoint="https://<service>.search.windows.net",
    api_key="<admin-key>",
    index_name="chunks",
)

prompt = FinancialExtractionPrompt()
extractor = FinancialMetricsExtractor(
    retriever=AzureAISearchRetriever(client=store.client),
    completion=StructuredCompletion(
        client=AzureOpenAIClient(),
        prompt=prompt,
        parser=PydanticParser(),
    ),
    prompt=prompt,
)

metrics = extractor.extract(company="Apple", year=2024)
```

## Environment

Azure AI Search:

| Variable | Purpose |
| --- | --- |
| `AZURE_SEARCH_ENDPOINT` | Search service endpoint |
| `AZURE_SEARCH_API_KEY` | Search admin/query key |
| `AZURE_SEARCH_INDEX_NAME` | Index containing ingested chunks |

Azure OpenAI variables are documented in `llm/README.md`. `main.py` and
`retrieval_debug.py` call `load_dotenv()` at import time.

## Persistence

`rag/main.py` saves results only when **both** `--company` and `--year` are
provided. It imports `database.save_metrics` lazily; if the `database/` package
does not exist, it logs a warning and skips persistence instead of failing the
extraction.

## Notes and limitations

1. **Keyword retrieval** — `AzureAISearchRetriever` uses `search_text`; the
   indexed `content_vector` is not queried yet.
2. **Fixed extraction query** — `retrieval.py` always uses the broad financial
   query; it is not user-question-driven.
3. **Empty context** — if no documents are retrieved, the prompt still runs and
   the model is expected to return `null`s. A warning is not currently logged.
4. **No chunk deduplication** — overlapping chunks are joined as-is.
5. **FinancialMetrics** — values may be strings or numbers; normalisation is
   left to downstream consumers.
