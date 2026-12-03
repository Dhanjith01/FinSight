"""Financial metrics extraction pipeline.

Composes retrieval with the generic structured-completion chain::

    RunnableLambda(prepare) | prompt | llm.with_structured_output(FinancialMetrics)

``company`` and ``year`` are optional at every level.
"""

from __future__ import annotations

from langchain_core.runnables import Runnable, RunnableLambda

from llm.completion import StructuredCompletion
from rag.models import FinancialMetrics
from rag.prompts.financial_extraction_prompt import FinancialExtractionPrompt
from rag.retrieval import retrieve_context
from vectorstore.retrieve.retrieve_interface import BaseRetriever

__all__ = ["FinancialMetricsExtractor"]


class FinancialMetricsExtractor:
    """Retrieve context and extract :class:`FinancialMetrics`."""

    def __init__(
        self,
        retriever: BaseRetriever,
        completion: StructuredCompletion,
        prompt: FinancialExtractionPrompt,
    ) -> None:
        self.retriever = retriever
        self.completion = completion
        self.prompt = prompt

    def build(self) -> Runnable:
        """Return the retrieval + extraction runnable."""

        def prepare(inputs: dict) -> dict:
            company = inputs.get("company")
            year = inputs.get("year")
            return {
                "scope": self.prompt.build_scope(company, year),
                "context": retrieve_context(
                    self.retriever, company=company, year=year
                ),
            }

        return RunnableLambda(prepare) | self.completion.build(
            FinancialMetrics
        )

    def extract_model(
        self,
        company: str | None = None,
        year: int | None = None,
    ) -> FinancialMetrics:
        """Return the extracted metrics as a Pydantic model."""
        return self.build().invoke({"company": company, "year": year})

    def extract(
        self,
        company: str | None = None,
        year: int | None = None,
    ) -> dict:
        """Return the extracted metrics as a plain dict."""
        return self.extract_model(company=company, year=year).model_dump()
