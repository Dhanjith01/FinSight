"""Chat endpoint backed by Azure AI Search + Azure OpenAI."""

from __future__ import annotations

import logging
import os
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from llm.client.azure_openai_client import AzureOpenAIClient
from vectorstore.retrieve.azure_ai_search_retriever import AzureAISearchRetriever
from vectorstore.retrieve.retrieve_interface import BaseRetriever
from vectorstore.store.azure_ai_search_vector_store import AzureAISearchVectorStore

logger = logging.getLogger(__name__)

router = APIRouter()

_REQUIRED_SEARCH_ENV = (
    "AZURE_SEARCH_ENDPOINT",
    "AZURE_SEARCH_API_KEY",
    "AZURE_SEARCH_INDEX_NAME",
)

_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an expert financial analyst. Use the following context "
            "from corporate reports to answer the user's question. If the "
            "context does not contain relevant information, politely indicate "
            "that you do not have enough data.\n\nContext:\n{context}",
        ),
        ("human", "{question}"),
    ]
)


class ChatRequest(BaseModel):
    """A question plus optional company/year filters."""

    question: str = Field(min_length=1)
    company: str | None = None
    year: int | None = None


class ChatResponse(BaseModel):
    """The model's answer."""

    answer: str


def _search_settings() -> dict[str, str]:
    """Return the Azure AI Search settings, raising if any are unset."""
    settings = {name: os.getenv(name) or "" for name in _REQUIRED_SEARCH_ENV}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing Azure AI Search settings: "
            + ", ".join(missing)
            + ". Set them in .env or the environment."
        )
    return settings


@lru_cache(maxsize=1)
def get_retriever() -> BaseRetriever:
    """Build the Azure AI Search retriever once per process."""
    settings = _search_settings()
    store = AzureAISearchVectorStore(
        endpoint=settings["AZURE_SEARCH_ENDPOINT"],
        api_key=settings["AZURE_SEARCH_API_KEY"],
        index_name=settings["AZURE_SEARCH_INDEX_NAME"],
    )
    return AzureAISearchRetriever(client=store.client)


@lru_cache(maxsize=1)
def get_chat_model() -> BaseChatModel:
    """Build the Azure OpenAI chat model once per process."""
    return AzureOpenAIClient().get_chat_model()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    retriever: BaseRetriever = Depends(get_retriever),
    model: BaseChatModel = Depends(get_chat_model),
) -> ChatResponse:
    """Answer a question using retrieved corporate-report context."""
    try:
        documents = await run_in_threadpool(
            retriever.invoke,
            query=request.question,
            company=request.company,
            year=request.year,
            top_k=5,
        )
        context = "\n\n".join(doc.page_content for doc in documents)

        chain = _PROMPT | model
        response = await chain.ainvoke(
            {"context": context, "question": request.question}
        )
        answer = response.content
        if not isinstance(answer, str):
            answer = str(answer)
        return ChatResponse(answer=answer)
    except Exception as exc:
        logger.exception("Chat request failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
