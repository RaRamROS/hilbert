"""Adaptador HTTP para Anthropic Claude (Messages API)."""

from __future__ import annotations

from typing import Any

import httpx

from hilbert_agent.providers.base import LLMProviderError, LLMRequest, LLMResponse

DEFAULT_CLAUDE_BASE_URL = "https://api.anthropic.com/v1"
ANTHROPIC_API_VERSION = "2023-06-01"


class ClaudeProvider:
    """Cliente ligero REST para Anthropic Messages API."""

    def __init__(
        self,
        *,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not api_key:
            raise LLMProviderError(
                "Anthropic Claude requiere una API Key configurada.",
                provider_id="claude",
            )
        self._model = model
        self._api_key = api_key
        self._base_url = (base_url or DEFAULT_CLAUDE_BASE_URL).rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    @property
    def provider_id(self) -> str:
        return "claude"

    @property
    def model(self) -> str:
        return self._model

    def complete(self, request: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
        }
        payload: dict[str, Any] = {
            "model": self._model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "system": request.system_prompt,
            "messages": [
                {"role": "user", "content": request.user_prompt},
            ],
        }

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"No fue posible conectar con Anthropic Claude ({type(exc).__name__}).",
                provider_id="claude",
            ) from exc

        if response.status_code >= 400:
            detail = _extract_claude_error(response)
            raise LLMProviderError(
                f"Anthropic Claude respondió HTTP {response.status_code}: {detail}",
                provider_id="claude",
                status_code=response.status_code,
            )

        data = response.json()
        blocks = data.get("content") or []
        text = "".join(
            str(block.get("text", ""))
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        ).strip()
        if not text:
            raise LLMProviderError(
                "Anthropic Claude devolvió una respuesta sin bloques de texto.",
                provider_id="claude",
            )

        return LLMResponse(content=text, provider_id="claude", model=self._model)


def _extract_claude_error(response: httpx.Response) -> str:
    try:
        body = response.json()
        err = body.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
    except ValueError:
        pass
    return "Verifica la validez de tu API Key o modelo seleccionado."
