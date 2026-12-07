"""Endpoints para configurar proveedores LLM, API keys cifradas y flujo OAuth 2.0 PKCE."""

from __future__ import annotations

import html
from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from app.dependencies import AppContainer, get_container
from app.security.oauth import OAuthFlowError
from hilbert_agent import AgentOutputParseError, LLMProviderError

router = APIRouter(tags=["providers"])


class UpdateProviderRequest(BaseModel):
    api_key: str | None = Field(
        default=None,
        description="API key opcional; se cifra con AES-256-GCM y nunca se devuelve.",
    )
    selected_model: str | None = None
    base_url: str | None = None


class StartOAuthRequest(BaseModel):
    client_id: str | None = Field(
        default=None,
        description="OAuth Client ID de aplicación de escritorio (ej. Google Cloud Desktop App).",
    )
    client_secret: str | None = None
    redirect_uri: str | None = Field(
        default=None,
        description="URI loopback opcional; por defecto usa /api/auth/oauth/callback del servidor local.",
    )
    scopes: list[str] | None = None


@router.get("/api/providers")
def list_providers(
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    configs = container.providers.list_public_configs()
    items = []
    for cfg in configs:
        item = asdict(cfg)
        item["oauth_supported"] = container.oauth.supports_provider(cfg.provider_id)
        items.append(item)
    return {"providers": items}


@router.put("/api/providers/{provider_id}")
def update_provider_config(
    provider_id: str,
    payload: UpdateProviderRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    try:
        current = container.providers.get_public_config(provider_id)
        target_model = (payload.selected_model or current.selected_model).strip()

        if provider_id == "local":
            target_url = (
                payload.base_url.strip()
                if payload.base_url is not None
                else (current.base_url or "http://127.0.0.1:11434/v1")
            )
            updated = container.providers.save_local_config(
                base_url=target_url,
                selected_model=target_model,
                api_key=payload.api_key,
            )
        elif payload.api_key and payload.api_key.strip():
            updated = container.providers.save_api_key(
                provider_id,
                api_key=payload.api_key,
                selected_model=target_model,
                base_url=payload.base_url,
            )
        else:
            # Permite cambiar el modelo seleccionado o base_url sin sobreescribir el secreto existente
            with container.db.connect() as conn:
                new_url = payload.base_url if payload.base_url is not None else current.base_url
                conn.execute(
                    """
                    UPDATE provider_configs
                    SET selected_model = ?, base_url = ?
                    WHERE provider_id = ?
                    """,
                    (target_model, new_url, provider_id),
                )
            updated = container.providers.get_public_config(provider_id)
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    result = asdict(updated)
    result["oauth_supported"] = container.oauth.supports_provider(provider_id)
    return result


@router.delete("/api/providers/{provider_id}/credentials")
def delete_provider_credentials(
    provider_id: str,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    try:
        cleared = container.providers.clear_credentials(provider_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    result = asdict(cleared)
    result["oauth_supported"] = container.oauth.supports_provider(provider_id)
    return result


@router.post("/api/providers/{provider_id}/test")
def test_provider_connection(
    provider_id: str,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    provider = container.resolve_llm_provider(provider_id)
    try:
        ok = container.agent.ping_provider(provider)
    except (LLMProviderError, AgentOutputParseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return {"ok": ok, "provider_id": provider.provider_id, "model": provider.model}


@router.post("/api/auth/oauth/{provider_id}/start")
def start_oauth_flow(
    provider_id: str,
    payload: StartOAuthRequest,
    request: Request,
    container: AppContainer = Depends(get_container),
) -> dict[str, str]:
    default_callback = str(request.url_for("oauth_callback"))
    redirect_uri = (payload.redirect_uri or default_callback).strip()
    try:
        auth_url, state = container.oauth.start_authorization(
            provider_id,
            redirect_uri=redirect_uri,
            client_id=payload.client_id,
            client_secret=payload.client_secret,
            scopes=payload.scopes,
        )
    except OAuthFlowError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "provider_id": provider_id,
        "authorization_url": auth_url,
        "state": state,
        "redirect_uri": redirect_uri,
    }


@router.get("/api/auth/oauth/callback", name="oauth_callback", response_model=None)
def oauth_callback(
    request: Request,
    state: str = Query(...),
    code: str | None = Query(default=None),
    error: str | None = Query(default=None),
    container: AppContainer = Depends(get_container),
) -> HTMLResponse | JSONResponse:
    wants_json = "application/json" in request.headers.get("accept", "")

    if error or not code:
        msg = f"Autorización OAuth cancelada o rechazada: {error or 'sin código'}"
        if wants_json:
            return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": msg})
        return HTMLResponse(content=_render_oauth_html(False, msg), status_code=400)

    try:
        provider_id, token_bundle, account_hint = container.oauth.exchange_code(
            state=state,
            code=code,
        )
        saved = container.providers.save_oauth_tokens(
            provider_id,
            token_bundle=token_bundle,
            account_hint=account_hint,
        )
    except OAuthFlowError as exc:
        if wants_json:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": str(exc)},
            )
        return HTMLResponse(content=_render_oauth_html(False, str(exc)), status_code=400)

    if wants_json:
        return JSONResponse(content=asdict(saved))

    success_msg = f"Cuenta conectada correctamente ({saved.masked_hint}) para '{provider_id}'."
    return HTMLResponse(content=_render_oauth_html(True, success_msg))


def _render_oauth_html(success: bool, message: str) -> str:
    safe_message = html.escape(message)
    title = "Conexión completada - Hilbert" if success else "Error OAuth - Hilbert"
    badge = "✅ Autenticación exitosa" if success else "⚠️ No se completó la autenticación"
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>{title}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc;
           display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px;
            padding: 2rem; max-width: 440px; text-align: center; }}
    p {{ color: #cbd5e1; line-height: 1.5; }}
  </style>
</head>
<body>
  <div class="card">
    <h2>{badge}</h2>
    <p>{safe_message}</p>
    <p><small>Ya puedes cerrar esta pestaña y volver a Hilbert.</small></p>
  </div>
</body>
</html>"""
