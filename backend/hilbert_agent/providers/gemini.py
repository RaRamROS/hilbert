"""Adaptador HTTP para Google Gemini compatible con API Key y OAuth 2.0 Bearer."""

from __future__ import annotations

from typing import Any

import httpx

from hilbert_agent.providers.base import LLMProviderError, LLMRequest, LLMResponse

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    """Cliente ligero REST para Google Gemini (`generateContent`).

    Nota de seguridad: Cuando se usa `api_key`, se envía en la cabecera
    `x-goog-api-key` y nunca en la query string de la URL para evitar
    filtraciones accidentales en trazas de red.
    """

    def __init__(
        self,
        *,
        model: str,
        api_key: str | None = None,
        oauth_access_token: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if not api_key and not oauth_access_token:
            raise LLMProviderError(
                "Google Gemini requiere una API Key o un token OAuth activo.",
                provider_id="google",
            )
        self._model = model
        self._api_key = api_key
        self._oauth_token = oauth_access_token
        self._base_url = (base_url or DEFAULT_GEMINI_BASE_URL).rstrip("/")
        self._timeout = timeout_seconds
        self._transport = transport

    @property
    def provider_id(self) -> str:
        return "google"

    @property
    def model(self) -> str:
        return self._model

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._oauth_token:
            headers["Authorization"] = f"Bearer {self._oauth_token}"
        elif self._api_key:
            headers["x-goog-api-key"] = self._api_key
        return headers

    def complete(self, request: LLMRequest) -> LLMResponse:
        url = f"{self._base_url}/models/{self._model}:generateContent"
        generation_config: dict[str, Any] = {
            "temperature": request.temperature,
            "maxOutputTokens": request.max_tokens,
        }
        if request.expect_json:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "systemInstruction": {
                "parts": [{"text": request.system_prompt}],
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": request.user_prompt}],
                }
            ],
            "generationConfig": generation_config,
        }

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(url, headers=self._build_headers(), json=payload)
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"No fue posible conectar con Google Gemini ({type(exc).__name__}).",
                provider_id="google",
            ) from exc

        if response.status_code >= 400:
            detail = _extract_error_message(response)
            raise LLMProviderError(
                f"Google Gemini respondió HTTP {response.status_code}: {detail}",
                provider_id="google",
                status_code=response.status_code,
            )

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError(
                "Google Gemini no devolvió candidatos en la respuesta.",
                provider_id="google",
            )

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts).strip()
        if not text:
            raise LLMProviderError(
                "Google Gemini devolvió una respuesta vacía.",
                provider_id="google",
            )

        return LLMResponse(content=text, provider_id="google", model=self._model)


def _extract_error_message(response: httpx.Response) -> str:
    try:
        body = response.json()
        err = body.get("error")
        if isinstance(err, dict) and err.get("message"):
            return str(err["message"])
    except ValueError:
        pass
    return "Verifica tus credenciales o cuota disponible."
