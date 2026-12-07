"""Fábrica desacoplada de proveedores LLM."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from hilbert_agent.providers.base import LLMProvider
from hilbert_agent.providers.claude import ClaudeProvider
from hilbert_agent.providers.gemini import GeminiProvider
from hilbert_agent.providers.openai_compat import OpenAICompatibleProvider


@dataclass(frozen=True)
class ProviderConnectionSpec:
    """Parámetros de conexión en memoria para instanciar un adaptador LLM."""

    provider_id: str
    model: str
    api_key: str | None = None
    oauth_access_token: str | None = None
    base_url: str | None = None
    timeout_seconds: float = 60.0


def create_provider(
    spec: ProviderConnectionSpec,
    *,
    transport: httpx.BaseTransport | None = None,
) -> LLMProvider:
    """Instancia el adaptador adecuado según `spec.provider_id`."""
    if spec.provider_id == "google":
        return GeminiProvider(
            model=spec.model,
            api_key=spec.api_key,
            oauth_access_token=spec.oauth_access_token,
            base_url=spec.base_url,
            timeout_seconds=spec.timeout_seconds,
            transport=transport,
        )
    if spec.provider_id == "claude":
        return ClaudeProvider(
            model=spec.model,
            api_key=spec.api_key,
            base_url=spec.base_url,
            timeout_seconds=spec.timeout_seconds,
            transport=transport,
        )
    if spec.provider_id in {"openai", "local"}:
        return OpenAICompatibleProvider(
            provider_id=spec.provider_id,
            model=spec.model,
            api_key=spec.api_key,
            oauth_access_token=spec.oauth_access_token,
            base_url=spec.base_url,
            timeout_seconds=spec.timeout_seconds,
            transport=transport,
        )
    raise ValueError(f"Proveedor desconocido: {spec.provider_id}")
