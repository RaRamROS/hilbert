"""Punto de entrada de la API local FastAPI para Hilbert."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import AppSettings
from app.dependencies import AppContainer
from app.routers import proofs, providers


def create_app(
    settings: AppSettings | None = None,
    *,
    llm_transport: httpx.BaseTransport | None = None,
    oauth_transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    """Crea la instancia de FastAPI restringida a orígenes loopback locales."""
    resolved_settings = settings or AppSettings.from_env()
    container = AppContainer(
        resolved_settings,
        llm_transport=llm_transport,
        oauth_transport=oauth_transport,
    )

    application = FastAPI(
        title="Hilbert Local API",
        version="0.1.0",
        description="API local para instruir y evaluar demostraciones matemáticas con IA.",
    )
    application.state.container = container

    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved_settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "Accept"],
    )

    @application.get("/api/health", tags=["system"])
    def health_check() -> dict[str, object]:
        return {
            "status": "ok",
            "service": "hilbert-backend",
            "pedagogical_level": container.agent.config.pedagogical_level,
        }

    application.include_router(providers.router)
    application.include_router(proofs.router)

    if os.environ.get("HILBERT_SERVE_STATIC") == "1":
        frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
        if (frontend_dist / "index.html").is_file():
            application.mount(
                "/",
                StaticFiles(directory=str(frontend_dist), html=True),
                name="frontend",
            )

    return application


_default_app: FastAPI | None = None


async def app(scope: dict[str, object], receive: object, send: object) -> None:
    """Punto ASGI perezoso para `uvicorn app.main:app` sin crear archivos al importar."""
    global _default_app
    if _default_app is None:
        _default_app = create_app()
    await _default_app(scope, receive, send)  # type: ignore[arg-type]

