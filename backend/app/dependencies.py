"""Contenedor de servicios locales e inyección de dependencias para FastAPI."""

from __future__ import annotations

import httpx
from fastapi import HTTPException, Request, status

from app.config import AppSettings
from app.db.connection import DatabaseManager
from app.db.repositories import ProviderConfigRepository, TheoremRepository
from app.security.oauth import OAuthFlowError, OAuthPKCEManager
from app.security.vault import CredentialVault, VaultError
from hilbert_agent import (
    HilbertAgentEngine,
    LLMProvider,
    LLMProviderError,
    ProviderConnectionSpec,
    create_provider,
)


class AppContainer:
    """Agrupa repositorios, bóveda, OAuth y motor aislado del agente."""

    def __init__(
        self,
        settings: AppSettings,
        *,
        llm_transport: httpx.BaseTransport | None = None,
        oauth_transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings
        self.db = DatabaseManager(settings.database_path)
        self.db.init_db()
        self.vault = CredentialVault(settings.master_key_path)
        self.theorems = TheoremRepository(self.db)
        self.providers = ProviderConfigRepository(self.db, self.vault)
        self.oauth = OAuthPKCEManager(transport=oauth_transport)
        self.agent = HilbertAgentEngine()
        self._llm_transport = llm_transport

    def resolve_llm_provider(
        self,
        provider_id: str,
        *,
        model_override: str | None = None,
    ) -> LLMProvider:
        """Resuelve credenciales cifradas en memoria e instancia el adaptador LLM."""
        try:
            public_cfg = self.providers.get_public_config(provider_id)
        except (ValueError, KeyError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        model = (model_override or public_cfg.selected_model).strip()
        api_key: str | None = None
        oauth_token: str | None = None

        try:
            if public_cfg.auth_mode == "api_key":
                api_key = self.providers.load_decrypted_api_key(provider_id)
            elif public_cfg.auth_mode == "oauth":
                bundle = self.providers.load_decrypted_oauth_tokens(provider_id)
                if bundle:
                    refreshed, changed = self.oauth.refresh_if_needed(provider_id, bundle)
                    if changed:
                        self.providers.save_oauth_tokens(
                            provider_id,
                            token_bundle=refreshed,
                            account_hint=public_cfg.masked_hint or f"OAuth ({provider_id})",
                            selected_model=public_cfg.selected_model,
                        )
                    oauth_token = str(refreshed["access_token"])
        except (VaultError, OAuthFlowError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(exc),
            ) from exc

        try:
            return create_provider(
                ProviderConnectionSpec(
                    provider_id=provider_id,
                    model=model,
                    api_key=api_key,
                    oauth_access_token=oauth_token,
                    base_url=public_cfg.base_url,
                    timeout_seconds=self.agent.config.timeout_seconds,
                ),
                transport=self._llm_transport,
            )
        except LLMProviderError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc


def get_container(request: Request) -> AppContainer:
    """Dependencia estándar para routers FastAPI."""
    container: AppContainer = request.app.state.container
    return container
