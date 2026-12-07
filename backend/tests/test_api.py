"""Pruebas de integración HTTP para la API FastAPI, OAuth 2.0 PKCE y ciclo de demostraciones."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi.testclient import TestClient

from app.config import AppSettings
from app.main import create_app


def _build_test_client(
    tmp_path: Path,
    *,
    llm_handler: object | None = None,
    oauth_handler: object | None = None,
) -> TestClient:
    settings = AppSettings(
        master_key_path=tmp_path / "vault" / "master.key",
        database_path=tmp_path / "data" / "hilbert_api.db",
    )
    llm_transport = httpx.MockTransport(llm_handler) if llm_handler else None  # type: ignore[arg-type]
    oauth_transport = httpx.MockTransport(oauth_handler) if oauth_handler else None  # type: ignore[arg-type]
    application = create_app(
        settings,
        llm_transport=llm_transport,
        oauth_transport=oauth_transport,
    )
    return TestClient(application)


def test_providers_crud_never_leaks_secrets_and_pings_cleanly(tmp_path: Path) -> None:
    def llm_mock(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer sk-openai-ultra-secret-9999"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok": true}'}}]},
        )

    client = _build_test_client(tmp_path, llm_handler=llm_mock)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    raw_secret = "sk-openai-ultra-secret-9999"
    put_res = client.put(
        "/api/providers/openai",
        json={"api_key": raw_secret, "selected_model": "gpt-4.1-mini"},
    )
    assert put_res.status_code == 200
    assert raw_secret not in put_res.text
    assert put_res.json()["is_configured"] is True
    assert put_res.json()["masked_hint"] == "****9999"

    list_res = client.get("/api/providers")
    assert list_res.status_code == 200
    assert raw_secret not in list_res.text

    ping_res = client.post("/api/providers/openai/test")
    assert ping_res.status_code == 200
    assert ping_res.json()["ok"] is True

    del_res = client.delete("/api/providers/openai/credentials")
    assert del_res.status_code == 200
    assert del_res.json()["is_configured"] is False


def test_oauth_pkce_loopback_flow_end_to_end(tmp_path: Path) -> None:
    seen_oauth_calls: list[httpx.Request] = []
    seen_gemini_headers: list[httpx.Headers] = []

    def oauth_mock(request: httpx.Request) -> httpx.Response:
        seen_oauth_calls.append(request)
        if "oauth2.googleapis.com/token" in str(request.url):
            form = parse_qs(request.content.decode("utf-8"))
            assert form["grant_type"] == ["authorization_code"]
            assert "code_verifier" in form
            return httpx.Response(
                200,
                json={
                    "access_token": "ya29.pkce_verified_access_token",
                    "refresh_token": "1//pkce_refresh_token",
                    "expires_in": 3600,
                },
            )
        if "userinfo" in str(request.url):
            return httpx.Response(200, json={"email": "alumno@universidad.edu"})
        return httpx.Response(404)

    def gemini_mock(request: httpx.Request) -> httpx.Response:
        seen_gemini_headers.append(request.headers)
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]},
        )

    client = _build_test_client(
        tmp_path,
        llm_handler=gemini_mock,
        oauth_handler=oauth_mock,
    )

    start_res = client.post(
        "/api/auth/oauth/google/start",
        json={"client_id": "123456-desktop.apps.googleusercontent.com"},
    )
    assert start_res.status_code == 200
    start_body = start_res.json()
    parsed_url = urlparse(start_body["authorization_url"])
    qs = parse_qs(parsed_url.query)
    assert qs["code_challenge_method"] == ["S256"]
    assert len(qs["code_challenge"][0]) >= 40
    state = start_body["state"]

    # Un state inválido debe ser rechazado (protección CSRF)
    bad_cb = client.get(
        "/api/auth/oauth/callback",
        params={"state": "tampered-state", "code": "auth-code-1"},
        headers={"Accept": "application/json"},
    )
    assert bad_cb.status_code == 400

    # Callback válido canjea tokens, los cifra y registra el correo como hint no sensible
    ok_cb = client.get(
        "/api/auth/oauth/callback",
        params={"state": state, "code": "auth-code-valid"},
        headers={"Accept": "application/json"},
    )
    assert ok_cb.status_code == 200
    assert ok_cb.json()["auth_mode"] == "oauth"
    assert ok_cb.json()["masked_hint"] == "alumno@universidad.edu"
    assert "ya29.pkce_verified_access_token" not in ok_cb.text

    # Al probar Google Gemini, el backend descifra internamente y usa Authorization: Bearer
    test_res = client.post("/api/providers/google/test")
    assert test_res.status_code == 200
    assert seen_gemini_headers[0]["authorization"] == "Bearer ya29.pkce_verified_access_token"


def test_full_proof_lifecycle_and_caching_avoid_repeating_solved_proofs(tmp_path: Path) -> None:
    llm_call_count = 0

    def local_llm_mock(request: httpx.Request) -> httpx.Response:
        nonlocal llm_call_count
        llm_call_count += 1
        payload = json.loads(request.content.decode("utf-8"))
        user_prompt = payload["messages"][1]["content"]

        if "marco contextual y axiomático" in user_prompt:
            content = {
                "canonical_title": "Irracionalidad de $\\sqrt{2}$",
                "domain": "Teoría de Números",
                "axioms": ["Todo entero $n$ cumple: $n^2$ es par $\\implies n$ es par."],
                "definitions": ["$x \\in \\mathbb{Q} \\iff x = p/q$ con $p,q \\in \\mathbb{Z}, q \\neq 0, \\gcd(p,q)=1$."],
                "suggested_methods": ["Reducción al absurdo"],
                "notation_notes": "Explicita que $p$ y $q$ son coprimos.",
            }
        elif "Hint de nivel" in user_prompt:
            content = {
                "level": 1,
                "title": "Plantea la hipótesis de contradicción",
                "hint_markdown": "Supón que $\\sqrt{2} = p/q$ con $\\gcd(p,q)=1$ y eleva al cuadrado.",
                "guiding_question": "¿Qué deduces sobre la paridad de $p^2$?",
            }
        else:
            content = {
                "status": "validated",
                "summary_markdown": "Demostración por contradicción impecable.",
                "step_feedback": [
                    {
                        "step_excerpt": "2q^2 = p^2 implica p par y luego q par",
                        "verdict": "valid",
                        "comment_markdown": "Contradice correctamente $\\gcd(p,q)=1$.",
                    }
                ],
                "axioms_used": ["Lema de paridad de cuadrados"],
                "missing_justifications": [],
                "next_action_suggestion": "Intenta generalizarlo para $\\sqrt{p}$ con $p$ primo.",
            }

        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(content)}}]},
        )

    client = _build_test_client(tmp_path, llm_handler=local_llm_mock)

    # 1. Consulta previa: aún no está resuelto
    lookup_before = client.get(
        "/api/theorems/lookup",
        params={"objective": "Demostrar que raíz de 2 es irracional"},
    )
    assert lookup_before.status_code == 200
    assert lookup_before.json()["already_solved"] is False

    # 2. Generar contexto axiomático por primera vez (invoca LLM)
    ctx_res = client.post(
        "/api/theorems/context",
        json={"objective": "Demostrar que raíz de 2 es irracional", "provider_id": "local"},
    )
    assert ctx_res.status_code == 200
    assert ctx_res.json()["cached"] is False
    theorem_id = ctx_res.json()["theorem"]["id"]
    assert llm_call_count == 1

    # 3. Consultar contexto con redacción equivalente reutiliza caché SQLite sin llamar al LLM
    ctx_cached = client.post(
        "/api/theorems/context",
        json={"objective": "Demuestra que $\\sqrt{2}$ es irracional.", "provider_id": "local"},
    )
    assert ctx_cached.status_code == 200
    assert ctx_cached.json()["cached"] is True
    assert ctx_cached.json()["theorem"]["id"] == theorem_id
    assert llm_call_count == 1

    # 4. Pedir hint nivel 1
    hint_res = client.post(
        f"/api/theorems/{theorem_id}/hints",
        json={"provider_id": "local", "current_draft": "Supongamos que es racional."},
    )
    assert hint_res.status_code == 200
    assert hint_res.json()["hint"]["level"] == 1

    # 5. Evaluar demostración y validarla
    eval_res = client.post(
        f"/api/theorems/{theorem_id}/evaluate",
        json={
            "provider_id": "local",
            "proof_markdown": "Supongamos $\\sqrt{2} = p/q$ con $\\gcd(p,q)=1$. Entonces $2q^2 = p^2$...",
        },
    )
    assert eval_res.status_code == 200
    assert eval_res.json()["evaluation"]["status"] == "validated"
    assert eval_res.json()["theorem"]["is_solved"] is True

    # 6. Nueva búsqueda con otra redacción detecta que la demostración YA FUE LOGRADA
    lookup_after = client.get(
        "/api/theorems/lookup",
        params={"objective": "Probar que sqrt(2) es irracional"},
    )
    assert lookup_after.status_code == 200
    after_data = lookup_after.json()
    assert after_data["already_solved"] is True
    assert after_data["validated_attempt"]["status"] == "validated"
