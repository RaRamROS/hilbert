"""Flujo OAuth 2.0 Authorization Code + PKCE (RFC 7636) para clientes locales."""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx

SESSION_TTL_SECONDS = 600


class OAuthFlowError(Exception):
    """Error controlado durante el inicio, canje o renovación OAuth 2.0 PKCE."""


@dataclass(frozen=True)
class OAuthProviderEndpointConfig:
    """Metadatos OAuth 2.0 del proveedor."""

    provider_id: str
    authorize_url: str
    token_url: str
    default_scopes: tuple[str, ...]
    userinfo_url: str | None = None


DEFAULT_OAUTH_ENDPOINTS: dict[str, OAuthProviderEndpointConfig] = {
    "google": OAuthProviderEndpointConfig(
        provider_id="google",
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        default_scopes=(
            "openid",
            "email",
            "https://www.googleapis.com/auth/cloud-platform",
            "https://www.googleapis.com/auth/generative-language.retriever",
        ),
        userinfo_url="https://openidconnect.googleapis.com/v1/userinfo",
    ),
}


@dataclass(frozen=True)
class PendingPKCESession:
    """Sesión PKCE efímera en memoria asociada a `state`."""

    provider_id: str
    state: str
    code_verifier: str
    client_id: str
    client_secret: str | None
    redirect_uri: str
    created_at: float


def generate_pkce_pair() -> tuple[str, str]:
    """Genera `(code_verifier, code_challenge)` usando SHA-256 base64url sin padding."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


class OAuthPKCEManager:
    """Gestiona sesiones PKCE efímeras, canje de código y refresco de tokens."""

    def __init__(
        self,
        *,
        endpoints: dict[str, OAuthProviderEndpointConfig] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._endpoints = dict(endpoints or DEFAULT_OAUTH_ENDPOINTS)
        self._transport = transport
        self._pending: dict[str, PendingPKCESession] = {}

    def supports_provider(self, provider_id: str) -> bool:
        return provider_id in self._endpoints

    def _purge_expired(self) -> None:
        now = time.time()
        expired = [
            st
            for st, sess in self._pending.items()
            if (now - sess.created_at) > SESSION_TTL_SECONDS
        ]
        for st in expired:
            self._pending.pop(st, None)

    def start_authorization(
        self,
        provider_id: str,
        *,
        redirect_uri: str,
        client_id: str | None = None,
        client_secret: str | None = None,
        scopes: list[str] | None = None,
    ) -> tuple[str, str]:
        """Inicia una sesión PKCE y devuelve `(authorization_url, state)`."""
        self._purge_expired()
        endpoint = self._endpoints.get(provider_id)
        if endpoint is None:
            raise OAuthFlowError(
                f"El proveedor '{provider_id}' no tiene flujo OAuth 2.0 PKCE público registrado; usa API Key."
            )

        env_prefix = f"HILBERT_{provider_id.upper()}_OAUTH_"
        resolved_client_id = (client_id or os.environ.get(f"{env_prefix}CLIENT_ID") or "").strip()
        resolved_secret = (
            client_secret or os.environ.get(f"{env_prefix}CLIENT_SECRET") or ""
        ).strip() or None

        if not resolved_client_id:
            raise OAuthFlowError(
                f"Se requiere un OAuth Client ID de escritorio para '{provider_id}' "
                f"(envíalo en la petición o define {env_prefix}CLIENT_ID)."
            )

        verifier, challenge = generate_pkce_pair()
        state = secrets.token_urlsafe(32)
        scope_list = scopes if scopes else list(endpoint.default_scopes)

        session = PendingPKCESession(
            provider_id=provider_id,
            state=state,
            code_verifier=verifier,
            client_id=resolved_client_id,
            client_secret=resolved_secret,
            redirect_uri=redirect_uri,
            created_at=time.time(),
        )
        self._pending[state] = session

        params = {
            "response_type": "code",
            "client_id": resolved_client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(scope_list),
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "access_type": "offline",
            "prompt": "consent",
        }
        auth_url = f"{endpoint.authorize_url}?{urlencode(params)}"
        return auth_url, state

    def exchange_code(self, *, state: str, code: str) -> tuple[str, dict[str, Any], str]:
        """Valida `state`, canjea `code` por tokens y devuelve `(provider_id, token_bundle, account_hint)`."""
        self._purge_expired()
        session = self._pending.pop(state, None)
        if session is None:
            raise OAuthFlowError("Estado OAuth inválido o expirado (posible intento CSRF o sesión caducada).")

        endpoint = self._endpoints[session.provider_id]
        form_data: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": session.redirect_uri,
            "client_id": session.client_id,
            "code_verifier": session.code_verifier,
        }
        if session.client_secret:
            form_data["client_secret"] = session.client_secret

        try:
            with httpx.Client(timeout=30.0, transport=self._transport) as client:
                token_resp = client.post(endpoint.token_url, data=form_data)
        except httpx.HTTPError as exc:
            raise OAuthFlowError(f"Error de red al canjear código OAuth: {type(exc).__name__}") from exc

        if token_resp.status_code >= 400:
            raise OAuthFlowError(
                f"El servidor OAuth rechazó el canje de código (HTTP {token_resp.status_code})."
            )

        raw_tokens = token_resp.json()
        access_token = raw_tokens.get("access_token")
        if not access_token:
            raise OAuthFlowError("La respuesta OAuth no incluyó `access_token`.")

        expires_in = int(raw_tokens.get("expires_in", 3600))
        bundle: dict[str, Any] = {
            "access_token": str(access_token),
            "refresh_token": raw_tokens.get("refresh_token"),
            "expires_at": int(time.time()) + expires_in,
            "client_id": session.client_id,
            "client_secret": session.client_secret,
        }

        account_hint = self._fetch_account_hint(endpoint, str(access_token))
        return session.provider_id, bundle, account_hint

    def refresh_if_needed(
        self,
        provider_id: str,
        token_bundle: dict[str, Any],
    ) -> tuple[dict[str, Any], bool]:
        """Renueva el `access_token` si expiró o vence en menos de 60 segundos."""
        expires_at = int(token_bundle.get("expires_at") or 0)
        if expires_at > (int(time.time()) + 60):
            return token_bundle, False

        refresh_token = token_bundle.get("refresh_token")
        client_id = token_bundle.get("client_id")
        endpoint = self._endpoints.get(provider_id)
        if not refresh_token or not client_id or endpoint is None:
            return token_bundle, False

        form_data: dict[str, str] = {
            "grant_type": "refresh_token",
            "refresh_token": str(refresh_token),
            "client_id": str(client_id),
        }
        if token_bundle.get("client_secret"):
            form_data["client_secret"] = str(token_bundle["client_secret"])

        try:
            with httpx.Client(timeout=30.0, transport=self._transport) as client:
                resp = client.post(endpoint.token_url, data=form_data)
        except httpx.HTTPError as exc:
            raise OAuthFlowError(f"Error de red al refrescar token OAuth: {type(exc).__name__}") from exc

        if resp.status_code >= 400:
            raise OAuthFlowError(
                f"No fue posible renovar la sesión OAuth de '{provider_id}' (HTTP {resp.status_code})."
            )

        data = resp.json()
        new_access = data.get("access_token")
        if not new_access:
            raise OAuthFlowError("Respuesta de refresco OAuth sin `access_token`.")

        updated = dict(token_bundle)
        updated["access_token"] = str(new_access)
        updated["expires_at"] = int(time.time()) + int(data.get("expires_in", 3600))
        if data.get("refresh_token"):
            updated["refresh_token"] = str(data["refresh_token"])
        return updated, True

    def _fetch_account_hint(self, endpoint: OAuthProviderEndpointConfig, access_token: str) -> str:
        if not endpoint.userinfo_url:
            return f"OAuth ({endpoint.provider_id})"
        try:
            with httpx.Client(timeout=10.0, transport=self._transport) as client:
                resp = client.get(
                    endpoint.userinfo_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
            if resp.status_code == 200:
                email = resp.json().get("email")
                if email:
                    return str(email)
        except Exception:
            pass
        return f"OAuth ({endpoint.provider_id})"
