"""Interface for the prompt layer.

Prompt implementations own wording only: they turn named inputs into a
:class:`langchain_core.prompts.ChatPromptTemplate`. They know nothing about
models, parsers or transport.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.prompts import ChatPromptTemplate

__all__ = ["BasePrompt"]


class BasePrompt(ABC):
    """Contract every prompt implementation must satisfy."""

    @abstractmethod
    def build_prompt(
        self,
        format_instructions: str | None = None,
    ) -> ChatPromptTemplate:
        """Build a reusable chat prompt template.

        Args:
            format_instructions: Optional parser-generated instructions
                describing the expected JSON shape. Implementations typically
                bind this into the template so callers do not need to pass it
                on every invocation.

        Returns:
            A ``ChatPromptTemplate`` whose remaining inputs are supplied at
            invocation time.
        """
