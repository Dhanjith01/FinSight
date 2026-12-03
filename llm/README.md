# LLM

Provider-agnostic model layer. It answers one question: *given a prompt
template and a Pydantic model, call an LLM and return the parsed object.*

It knows nothing about Azure AI Search, finance or RAG. Those live in `rag/`
(and future chat/API modules), which import this folder.

## Directory layout

```
llm/
├── client/
│   ├── client_interface.py        # BaseLLMClient -> BaseChatModel
│   └── azure_openai_client.py     # AzureOpenAIClient -> AzureChatOpenAI
├── prompt/
│   └── prompt_interface.py        # BasePrompt -> ChatPromptTemplate
├── parser/
│   ├── parser_interface.py        # BaseParser -> BaseOutputParser
│   └── pydantic_parser.py         # PydanticParser
└── completion.py                  # StructuredCompletion (LCEL chain builder)
```

## Usage

Plain chat:

```python
from llm.client.azure_openai_client import AzureOpenAIClient
from llm.prompt.prompt_interface import BasePrompt  # domain prompts live elsewhere

llm = AzureOpenAIClient().get_chat_model()
response = llm.invoke(
    [("system", "You are helpful."), ("human", "Hello")]
)
```

Structured output with native structured outputs and a parser fallback:

```python
from pydantic import BaseModel
from llm.client.azure_openai_client import AzureOpenAIClient
from llm.completion import StructuredCompletion
from llm.parser.pydantic_parser import PydanticParser


class Answer(BaseModel):
    value: str


completion = StructuredCompletion(
    client=AzureOpenAIClient(),
    prompt=my_prompt,          # implements BasePrompt
    parser=PydanticParser(),
)

parsed = completion.invoke({"context": "...", "scope": ""}, Answer)
```

## How the chain works

`StructuredCompletion.build(response_model)` composes:

```python
# primary: native structured output
prompt | llm.with_structured_output(response_model)

# fallback: raw text + Pydantic parsing
prompt(format_instructions) | llm | PydanticParser.get_parser(response_model)

primary.with_fallbacks([fallback])
```

If the deployment rejects structured output, `with_fallbacks` runs the text
path and the parser extracts and validates JSON. `PydanticParser` also handles
`null`/empty output (returns an empty model) and JSON wrapped in prose.

## Interfaces

| File | Contract | Product |
| --- | --- | --- |
| `client/client_interface.py` | `BaseLLMClient` | `get_chat_model(model=None) -> BaseChatModel` |
| `prompt/prompt_interface.py` | `BasePrompt` | `build_prompt(format_instructions=None) -> ChatPromptTemplate` |
| `parser/parser_interface.py` | `BaseParser` | `get_format_instructions(response_model)` and `get_parser(response_model) -> BaseOutputParser` |

Implementations are LangChain-native: the client returns a `BaseChatModel`,
prompts return `ChatPromptTemplate`, parsers return `BaseOutputParser`. All
three are Runnables, which is what makes the LCEL composition and
`with_fallbacks` possible.

## Environment

`AzureOpenAIClient` reads, in order, constructor arguments then:

| Variable | Purpose |
| --- | --- |
| `AZURE_OPENAI_API_KEY` | Azure OpenAI key |
| `AZURE_OPENAI_API_VERSION` | API version |
| `AZURE_OPENAI_ENDPOINT` | Resource endpoint |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | Default deployment name |

Missing settings raise `RuntimeError` from `get_chat_model()`.

## Dependencies

| Package | Used by |
| --- | --- |
| `langchain-core` | `BaseChatModel`, `ChatPromptTemplate`, `BaseOutputParser`, `Runnable` |
| `langchain-openai` | `AzureChatOpenAI` |
| `pydantic` | Response models and validation |

## Limitations / next steps

1. **Fallback is broad** — `with_fallbacks` retries on any exception, not only
   "structured output unsupported" errors.
2. **No retry/backoff** — add `.with_retry()` around the chain if needed.
3. **Single provider** — only Azure OpenAI is implemented; add another client
   returning a different `BaseChatModel` without touching prompts or parsers.
4. **No streaming** — structured output is invoked non-streaming.
