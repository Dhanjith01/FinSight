"""Interface for the LLM client layer.

A client encapsulates provider configuration (credentials, endpoint, default
deployment) and exposes a LangChain chat model. Everything downstream is
written against :class:`langchain_core.language_models.BaseChatModel`, so
swapping providers does not change prompts, parsers or pipelines.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from langchain_core.language_models import BaseChatModel

__all__ = ["BaseLLMClient"]


class BaseLLMClient(ABC):
    """Contract every LLM client implementation must satisfy."""

    @abstractmethod
    def get_chat_model(self, model: str | None = None) -> BaseChatModel:
        """Return a LangChain chat model.

        Args:
            model: Optional deployment/model name overriding the client
                default.

        Returns:
            A LangChain chat model ready for ``invoke`` or LCEL composition.
        """
