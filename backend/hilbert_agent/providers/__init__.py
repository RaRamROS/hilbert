"""Adaptadores HTTP desacoplados para proveedores LLM en la nube y locales."""

from hilbert_agent.providers.base import (
    LLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
)
from hilbert_agent.providers.registry import ProviderConnectionSpec, create_provider

__all__ = [
    "LLMProvider",
    "LLMProviderError",
    "LLMRequest",
    "LLMResponse",
    "ProviderConnectionSpec",
    "create_provider",
]
