"""Protocolo base y estructuras de transporte para proveedores LLM."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMRequest:
    """Solicitud agnóstica de proveedor generada por el motor del agente."""

    system_prompt: str
    user_prompt: str
    temperature: float = 0.2
    max_tokens: int = 2048
    expect_json: bool = True


@dataclass(frozen=True)
class LLMResponse:
    """Respuesta cruda normalizada desde cualquier proveedor LLM."""

    content: str
    provider_id: str
    model: str


class LLMProviderError(Exception):
    """Error controlado de comunicación o autenticación con un proveedor LLM."""

    def __init__(
        self,
        message: str,
        *,
        provider_id: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.provider_id = provider_id
        self.status_code = status_code


class LLMProvider(Protocol):
    """Interfaz común implementada por Gemini, Claude, OpenAI y modelos locales."""

    @property
    def provider_id(self) -> str: ...

    @property
    def model(self) -> str: ...

    def complete(self, request: LLMRequest) -> LLMResponse: ...
