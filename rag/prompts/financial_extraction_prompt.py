"""Financial KPI extraction prompt.

Implements :class:`llm.prompt.prompt_interface.BasePrompt`. Company and year
are optional: the prompt receives a pre-built ``{scope}`` block so absent
values never render as ``None``.
"""

from __future__ import annotations

from langchain_core.prompts import ChatPromptTemplate

from llm.prompt.prompt_interface import BasePrompt

__all__ = ["FinancialExtractionPrompt"]

_SYSTEM_MESSAGE = "You are an expert financial analyst."

_HUMAN_TEMPLATE = """{scope}

Context:
{context}

Extract the following information:

1. Revenue
2. Net Income
3. Operating Income
4. Cash Flow from Operating Activities
5. Total Assets
6. Total Liabilities
7. Top Risk Factors
8. Top Growth Drivers

Instructions:

- Use only the provided context.
- Return null if unavailable.
- Financial values must match the report exactly.
- Risk factors should be concise.
- Growth drivers should be concise.
- Return valid JSON only.

{format_instructions}"""


class FinancialExtractionPrompt(BasePrompt):
    """Prompt for extracting financial KPIs from retrieved context."""

    @staticmethod
    def build_scope(
        company: str | None = None,
        year: int | None = None,
    ) -> str:
        """Render the optional company/year header lines."""
        lines = []
        if company:
            lines.append(f"Company: {company}")
        if year is not None:
            lines.append(f"Year: {year}")
        return "\n".join(lines)

    def build_prompt(
        self,
        format_instructions: str | None = None,
    ) -> ChatPromptTemplate:
        """Return the extraction template.

        ``scope``, ``context`` and (optionally) ``format_instructions`` are
        bound into the template, so callers only supply ``scope`` and
        ``context`` at invocation time.
        """
        return ChatPromptTemplate.from_messages(
            [
                ("system", _SYSTEM_MESSAGE),
                ("human", _HUMAN_TEMPLATE),
            ]
        ).partial(format_instructions=format_instructions or "")
