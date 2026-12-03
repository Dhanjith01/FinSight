"""Pydantic output parser implementation.

Implements :class:`llm.parser.parser_interface.BaseParser` on top of LangChain's
``PydanticOutputParser``, retaining the defensive behaviour of the original
RAG fallback: empty/``null`` output yields an empty model and stray prose
around the JSON object is tolerated.
"""

from __future__ import annotations

import re

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel

from llm.parser.parser_interface import BaseParser

__all__ = ["PydanticParser"]

_NULL_OUTPUTS = {"", "null", "none"}
_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.S)


class _SafePydanticOutputParser(PydanticOutputParser):
    """``PydanticOutputParser`` tolerant of null and fenced/prose output."""

    def parse(self, text: str) -> BaseModel:
        candidate = text.strip()

        if candidate.lower() in _NULL_OUTPUTS:
            # The model explicitly returned nothing; honour the schema defaults.
            return self.pydantic_object.model_construct()

        try:
            return super().parse(candidate)
        except OutputParserException as exc:
            match = _JSON_OBJECT_RE.search(candidate)
            if match and match.group(0) != candidate:
                try:
                    return super().parse(match.group(0))
                except OutputParserException:
                    pass

            raise OutputParserException(
                f"Failed to parse {self.pydantic_object.__name__} from model "
                f"output: {exc}",
                llm_output=text,
            ) from exc


class PydanticParser(BaseParser):
    """Build Pydantic-backed parsers and their format instructions."""

    def get_format_instructions(self, response_model: type[BaseModel]) -> str:
        """Return JSON format instructions for ``response_model``."""
        return PydanticOutputParser(
            pydantic_object=response_model
        ).get_format_instructions()

    def get_parser(
        self,
        response_model: type[BaseModel],
    ) -> _SafePydanticOutputParser:
        """Return a null-tolerant parser for ``response_model``."""
        return _SafePydanticOutputParser(pydantic_object=response_model)
