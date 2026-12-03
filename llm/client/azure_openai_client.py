"""Azure OpenAI client implementation.

Implements :class:`llm.client.client_interface.BaseLLMClient` by returning a
configured :class:`langchain_openai.AzureChatOpenAI` instance.
"""

from __future__ import annotations

import os

from langchain_openai import AzureChatOpenAI

from llm.client.client_interface import BaseLLMClient

__all__ = ["AzureOpenAIClient"]

_REQUIRED_SETTINGS = {
    "api_key": "AZURE_OPENAI_API_KEY",
    "api_version": "AZURE_OPENAI_API_VERSION",
    "azure_endpoint": "AZURE_OPENAI_ENDPOINT",
    "deployment": "AZURE_OPENAI_CHAT_DEPLOYMENT",
}


class AzureOpenAIClient(BaseLLMClient):
    """Build Azure OpenAI chat models from explicit values or environment."""

    def __init__(
        self,
        api_key: str | None = None,
        api_version: str | None = None,
        azure_endpoint: str | None = None,
        deployment: str | None = None,
        temperature: float = 0.0,
    ) -> None:
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self.api_version = api_version or os.getenv("AZURE_OPENAI_API_VERSION")
        self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.deployment = deployment or os.getenv(
            "AZURE_OPENAI_CHAT_DEPLOYMENT"
        )
        self.temperature = temperature

    def get_chat_model(self, model: str | None = None) -> AzureChatOpenAI:
        """Return an ``AzureChatOpenAI`` for ``model`` or the default deployment.

        Raises:
            RuntimeError: If a required setting is missing.
        """
        missing = [
            env_name
            for attr, env_name in _REQUIRED_SETTINGS.items()
            if attr != "deployment" and not getattr(self, attr)
        ]
        if model is None and not self.deployment:
            missing.append(_REQUIRED_SETTINGS["deployment"])
        if missing:
            raise RuntimeError(
                "Missing Azure OpenAI settings: "
                + ", ".join(missing)
                + ". Set them in the environment or pass them to "
                "AzureOpenAIClient."
            )

        return AzureChatOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.azure_endpoint,
            azure_deployment=model or self.deployment,
            temperature=self.temperature,
        )
