"""Interface for the output parser layer.

Parsers convert raw model text into a structured Pydantic object. The
interface also exposes the parser's format instructions so prompts can
describe the expected JSON without importing Pydantic details themselves.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.output_parsers import BaseOutputParser
from pydantic import BaseModel

__all__ = ["BaseParser"]


class BaseParser(ABC):
    """Contract every output parser implementation must satisfy."""

    @abstractmethod
    def get_format_instructions(self, response_model: type[BaseModel]) -> str:
        """Return instructions describing the JSON for ``response_model``."""

    @abstractmethod
    def get_parser(
        self,
        response_model: type[BaseModel],
    ) -> BaseOutputParser:
        """Return a LangChain parser producing ``response_model`` instances."""
