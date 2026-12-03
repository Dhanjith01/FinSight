"""Structured-completion chain.

Composes the three independent layers into an LCEL pipeline::

    prompt | model.with_structured_output(response_model)   # native path
    prompt | model | parser                                 # fallback path

The native path is used first. If the deployment rejects structured output
(or the call fails for any other reason), ``with_fallbacks`` retries with plain
text generation and the Pydantic parser.
"""

from __future__ import annotations

from langchain_core.runnables import Runnable
from pydantic import BaseModel

from llm.client.client_interface import BaseLLMClient
from llm.parser.parser_interface import BaseParser
from llm.prompt.prompt_interface import BasePrompt

__all__ = ["StructuredCompletion"]


class StructuredCompletion:
    """Build reusable prompt -> model -> parsed-model chains."""

    def __init__(
        self,
        client: BaseLLMClient,
        prompt: BasePrompt,
        parser: BaseParser,
        model: str | None = None,
    ) -> None:
        self.client = client
        self.prompt = prompt
        self.parser = parser
        self.model = model

    def build(
        self,
        response_model: type[BaseModel],
        include_format_instructions: bool = True,
    ) -> Runnable:
        """Return a runnable producing ``response_model`` instances.

        Args:
            response_model: Pydantic model describing the desired output.
            include_format_instructions: Add the parser's JSON instructions to
                the fallback prompt.
        """
        llm = self.client.get_chat_model(self.model)

        primary_prompt = self.prompt.build_prompt()
        format_instructions = (
            self.parser.get_format_instructions(response_model)
            if include_format_instructions
            else None
        )
        fallback_prompt = self.prompt.build_prompt(format_instructions)

        primary = primary_prompt | llm.with_structured_output(response_model)
        fallback = (
            fallback_prompt
            | llm
            | self.parser.get_parser(response_model)
        )

        return primary.with_fallbacks([fallback], exceptions_to_handle=(Exception,))

    def invoke(
        self,
        inputs: dict,
        response_model: type[BaseModel],
    ) -> BaseModel:
        """Convenience wrapper around :meth:`build` for one-off calls."""
        return self.build(response_model).invoke(inputs)
