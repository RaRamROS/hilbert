"""Adaptador HTTP compatible con OpenAI ChatGPT y servidores locales (Ollama, LM Studio, vLLM)."""

from __future__ import annotations

from typing import Any

import httpx

from hilbert_agent.providers.base import LLMProviderError, LLMRequest, LLMResponse

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_LOCAL_BASE_URL = "http://127.0.0.1:11434/v1"


class OpenAICompatibleProvider:
    """Cliente REST para `/chat/completions` usado por OpenAI y modelos locales."""

    def __init__(
        self,
        *,
        provider_id: str,
        model: str,
        api_key: str | None = None,
        oauth_access_token: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 120.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if provider_id not in {"openai", "local"}:
            raise ValueError(f"provider_id inválido para OpenAICompatibleProvider: {provider_id}")

        bearer = oauth_access_token or api_key
        if provider_id == "openai" and not bearer:
            raise LLMProviderError(
                "OpenAI requiere una API Key configurada.",
                provider_id="openai",
            )

        default_url = DEFAULT_OPENAI_BASE_URL if provider_id == "openai" else DEFAULT_LOCAL_BASE_URL
        self._provider_id = provider_id
        self._model = model
        self._bearer = bearer
        self._base_url = (base_url or default_url).rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    @property
    def provider_id(self) -> str:
        return self._provider_id

    @property
    def model(self) -> str:
        return self._model

    def complete(self, request: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._bearer:
            headers["Authorization"] = f"Bearer {self._bearer}"

        payload: dict[str, Any] = {
            "model": self._model,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
        }
        # Activa muestreo JSON estructurado tanto en OpenAI como en Ollama / vLLM.
        # Si un servidor local antiguo rechaza `response_format` con HTTP 400, se reintenta sin él.
        if request.expect_json:
            payload["response_format"] = {"type": "json_object"}

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(url, headers=headers, json=payload)
                if (
                    response.status_code == 400
                    and self._provider_id == "local"
                    and "response_format" in payload
                ):
                    fallback_payload = {
                        k: v for k, v in payload.items() if k != "response_format"
                    }
                    response = client.post(url, headers=headers, json=fallback_payload)
        except httpx.HTTPError as exc:
            label = (
                "OpenAI"
                if self._provider_id == "openai"
                else f"el servidor local ({self._base_url})"
            )
            raise LLMProviderError(
                f"No fue posible conectar con {label} ({type(exc).__name__}).",
                provider_id=self._provider_id,
            ) from exc

        if response.status_code >= 400:
            detail = _extract_openai_error(response)
            raise LLMProviderError(
                f"Proveedor '{self._provider_id}' respondió HTTP {response.status_code}: {detail}",
                provider_id=self._provider_id,
                status_code=response.status_code,
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError(
                f"Proveedor '{self._provider_id}' no devolvió opciones en `choices`.",
                provider_id=self._provider_id,
            )

        message = choices[0].get("message") or {}
        text = str(message.get("content") or "").strip()
        if not text:
            raise LLMProviderError(
                f"Proveedor '{self._provider_id}' devolvió un mensaje vacío.",
                provider_id=self._provider_id,
            )

        return LLMResponse(content=text, provider_id=self._provider_id, model=self._model)


def _extract_openai_error(response: httpx.Response) -> str:
    try:
        body = response.json()
        err = body.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
        if isinstance(err, str) and err:
            return err
    except ValueError:
        pass
    return "Revisa la configuración del modelo, endpoint o credenciales."
