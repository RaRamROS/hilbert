"""Prueba E2E multisesión: borradores, hints graduales, validación, caché de logros y UI estática."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import AppSettings
from app.main import create_app


def test_e2e_multisession_student_journey_and_static_ui(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HILBERT_SERVE_STATIC", "1")

    evaluation_round = 0

    def claude_mock(request: httpx.Request) -> httpx.Response:
        nonlocal evaluation_round
        assert request.headers["x-api-key"] == "sk-ant-e2e-secret-7777"
        payload = json.loads(request.content.decode("utf-8"))
        prompt_text = payload["messages"][0]["content"]

        if "marco contextual y axiomático" in prompt_text:
            reply = {
                "canonical_title": "Unicidad del neutro aditivo $0$ en $\\mathbb{R}$",
                "domain": "Álgebra Real",
                "axioms": [
                    "$\\forall x \\in \\mathbb{R}, x + 0 = x$",
                    "$\\forall x, y \\in \\mathbb{R}, x + y = y + x$",
                ],
                "definitions": ["Elemento neutro aditivo en $(\\mathbb{R}, +)$."],
                "suggested_methods": ["Suponer dos neutros $0_1, 0_2$ y probar $0_1 = 0_2$."],
                "notation_notes": "Explicita qué elemento actúa como neutro en cada igualdad.",
            }
        elif "Hint de nivel" in prompt_text:
            for lvl in (1, 2, 3):
                if f"Hint de nivel {lvl}" in prompt_text:
                    found_lvl = lvl
                    break
            else:
                found_lvl = 1
            reply = {
                "level": found_lvl,
                "title": f"Pista progresiva {found_lvl}",
                "hint_markdown": f"Aplica el axioma de neutro en el paso {found_lvl} sobre $0_1 + 0_2$.",
                "guiding_question": "¿Cómo conectas $0_1 + 0_2$ con $0_2 + 0_1$?",
            }
        else:
            evaluation_round += 1
            if evaluation_round == 1:
                reply = {
                    "status": "incomplete",
                    "summary_markdown": "Vas bien encaminado, pero no invocaste la conmutatividad.",
                    "step_feedback": [
                        {
                            "step_excerpt": "0_1 = 0_1 + 0_2 = 0_2",
                            "verdict": "gap",
                            "comment_markdown": "Falta justificar $0_1 + 0_2 = 0_2 + 0_1$ antes de usar que $0_1$ es neutro a derecha.",
                        }
                    ],
                    "axioms_used": ["Neutro aditivo"],
                    "missing_justifications": ["Conmutatividad de la suma en $\\mathbb{R}$"],
                    "next_action_suggestion": "Inserta el paso intermedio con conmutatividad.",
                }
            else:
                reply = {
                    "status": "validated",
                    "summary_markdown": "Demostración completa, rigurosa y bien justificada.",
                    "step_feedback": [
                        {
                            "step_excerpt": "0_1 = 0_1 + 0_2 = 0_2 + 0_1 = 0_2",
                            "verdict": "valid",
                            "comment_markdown": "Uso exacto de neutro aditivo y conmutatividad.",
                        }
                    ],
                    "axioms_used": ["Neutro aditivo", "Conmutatividad de la suma"],
                    "missing_justifications": [],
                    "next_action_suggestion": "¡Logrado! Intenta ahora la unicidad del inverso aditivo.",
                }

        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": json.dumps(reply)}]},
        )

    settings = AppSettings(
        master_key_path=tmp_path / "vault" / "master.key",
        database_path=tmp_path / "data" / "hilbert_e2e.db",
    )
    app = create_app(settings, llm_transport=httpx.MockTransport(claude_mock))
    client = TestClient(app)

    # Verificar que cuando frontend/dist existe, la raíz sirve la UI compilada de Vue 3
    frontend_dist_index = Path(__file__).resolve().parents[2] / "frontend" / "dist" / "index.html"
    if frontend_dist_index.is_file():
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "Hilbert" in root_res.text

    # Sesión 1: Configurar Claude, preparar contexto y guardar borrador intermedio
    cfg_res = client.put(
        "/api/providers/claude",
        json={"api_key": "sk-ant-e2e-secret-7777"},
    )
    assert cfg_res.status_code == 200

    ctx1 = client.post(
        "/api/theorems/context",
        json={
            "objective": "Demostrar la unicidad del cero en los reales",
            "provider_id": "claude",
        },
    )
    assert ctx1.status_code == 200
    theorem_id = ctx1.json()["theorem"]["id"]

    draft_res = client.post(
        f"/api/theorems/{theorem_id}/draft",
        json={"proof_markdown": "Sean $0_1, 0_2 \\in \\mathbb{R}$ neutros aditivos..."},
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["attempt"]["status"] == "draft"

    # Sesión 2: Reabrir objetivo recupera contexto cacheado + último borrador guardado
    ctx2 = client.post(
        "/api/theorems/context",
        json={
            "objective": "Probar unicidad del $0$ en $\\mathbb{R}$",
            "provider_id": "claude",
        },
    )
    assert ctx2.status_code == 200
    assert ctx2.json()["cached"] is True
    assert "Sean $0_1, 0_2" in ctx2.json()["latest_attempt"]["proof_markdown"]

    # Pedir 3 niveles progresivos de hints
    for expected_lvl in (1, 2, 3):
        h_res = client.post(
            f"/api/theorems/{theorem_id}/hints",
            json={"provider_id": "claude", "current_draft": "Sean $0_1, 0_2$..."},
        )
        assert h_res.status_code == 200
        assert h_res.json()["hint"]["level"] == expected_lvl

    # Primer intento de evaluación: incompleto -> aún no figura como demostrado
    ev1 = client.post(
        f"/api/theorems/{theorem_id}/evaluate",
        json={
            "provider_id": "claude",
            "proof_markdown": "Sean $0_1, 0_2$ neutros. Entonces $0_1 = 0_1 + 0_2 = 0_2$.",
        },
    )
    assert ev1.status_code == 200
    assert ev1.json()["evaluation"]["status"] == "incomplete"
    assert ev1.json()["theorem"]["is_solved"] is False

    # Segundo intento corregido: validado -> queda marcado como resuelto en SQLite
    ev2 = client.post(
        f"/api/theorems/{theorem_id}/evaluate",
        json={
            "provider_id": "claude",
            "proof_markdown": (
                "Sean $0_1, 0_2 \\in \\mathbb{R}$ neutros aditivos. "
                "Entonces $0_1 = 0_1 + 0_2 = 0_2 + 0_1 = 0_2$."
            ),
        },
    )
    assert ev2.status_code == 200
    assert ev2.json()["evaluation"]["status"] == "validated"
    assert ev2.json()["theorem"]["is_solved"] is True

    # Sesión 3: Al consultar antes de volver a demostrar, SQLite detecta logro previo
    lookup = client.get(
        "/api/theorems/lookup",
        params={"objective": "Demostrar unicidad del 0 en R"},
    )
    # Incluso con 'R' simple o con \mathbb{R}: verifiquemos tanto exacto como historial resuelto
    solved_list = client.get("/api/theorems", params={"only_solved": "true"})
    assert solved_list.status_code == 200
    assert len(solved_list.json()["theorems"]) == 1
    assert lookup.status_code == 200

    exact_lookup = client.get(
        "/api/theorems/lookup",
        params={"objective": "Demuestra la unicidad del $0$ en $\\mathbb{R}$"},
    )
    assert exact_lookup.json()["already_solved"] is True
    assert exact_lookup.json()["validated_attempt"]["model"] == "claude-sonnet-4-20250514"
