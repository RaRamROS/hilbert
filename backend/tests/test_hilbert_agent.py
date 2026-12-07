"""Pruebas unitarias del núcleo aislado `hilbert_agent` y sus adaptadores HTTP."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import httpx
import pytest

import hilbert_agent
from hilbert_agent import (
    ContextPack,
    HilbertAgentEngine,
    HintResponse,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
    ProofEvaluation,
    ProviderConnectionSpec,
    create_provider,
    extract_json_object,
)

FORBIDDEN_IMPORTS = {"fastapi", "sqlite3", "starlette", "uvicorn", "app"}


def test_architectural_isolation_no_web_or_db_imports() -> None:
    """Garantiza por análisis AST que `hilbert_agent` permanezca 100% desacoplado."""
    package_dir = Path(hilbert_agent.__file__).resolve().parent
    py_files = list(package_dir.rglob("*.py"))
    assert len(py_files) >= 6

    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".")[0]
                    assert root_mod not in FORBIDDEN_IMPORTS, (
                        f"Violación de aislamiento en {py_file.name}: import {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".")[0]
                assert root_mod not in FORBIDDEN_IMPORTS, (
                    f"Violación de aislamiento en {py_file.name}: from {node.module}"
                )


def test_extract_json_handles_markdown_fences_and_latex_backslashes() -> None:
    raw_local_output = """Claro, aquí tienes la respuesta:
```json
{
  "canonical_title": "Irracionalidad de \\sqrt{2}",
  "domain": "Teoría de Números",
  "axioms": ["Si p^2 es par entonces p \\in 2\\mathbb{Z}"]
}
```
"""
    # Simulamos también una barra simple `\sqrt` no escapada típica de modelos locales pequeños
    raw_unescaped = raw_local_output.replace("\\\\sqrt{2}", "\\sqrt{2}").replace("\\\\in", "\\in")
    parsed = extract_json_object(raw_unescaped)
    assert parsed["domain"] == "Teoría de Números"
    assert "\\sqrt{2}" in parsed["canonical_title"]


def test_gemini_adapter_supports_api_key_header_and_oauth_bearer() -> None:
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": '{"ok": true}'}]}}
                ]
            },
        )

    transport = httpx.MockTransport(handler)

    # 1. Con API Key: debe viajar en cabecera `x-goog-api-key` y NUNCA en la URL
    p_key = create_provider(
        ProviderConnectionSpec(
            provider_id="google",
            model="gemini-2.5-flash",
            api_key="AIzaSecretKey123",
        ),
        transport=transport,
    )
    res_key = p_key.complete(LLMRequest(system_prompt="sys", user_prompt="usr"))
    assert res_key.content == '{"ok": true}'
    assert "AIzaSecretKey123" not in str(captured_requests[0].url)
    assert captured_requests[0].headers["x-goog-api-key"] == "AIzaSecretKey123"

    # 2. Con OAuth 2.0: debe viajar como Authorization: Bearer
    p_oauth = create_provider(
        ProviderConnectionSpec(
            provider_id="google",
            model="gemini-2.5-flash",
            oauth_access_token="ya29.oauth_token_xyz",
        ),
        transport=transport,
    )
    p_oauth.complete(LLMRequest(system_prompt="sys", user_prompt="usr"))
    assert captured_requests[1].headers["authorization"] == "Bearer ya29.oauth_token_xyz"


def test_claude_adapter_sends_messages_payload_and_handles_http_errors() -> None:
    def ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "sk-ant-test"
        assert request.headers["anthropic-version"] == "2023-06-01"
        body = json.loads(request.content.decode("utf-8"))
        assert body["system"] == "instruccion base"
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": '{"ok": true}'}]},
        )

    provider = create_provider(
        ProviderConnectionSpec(
            provider_id="claude",
            model="claude-sonnet-4-20250514",
            api_key="sk-ant-test",
        ),
        transport=httpx.MockTransport(ok_handler),
    )
    res = provider.complete(LLMRequest(system_prompt="instruccion base", user_prompt="hola"))
    assert res.provider_id == "claude"
    assert res.content == '{"ok": true}'

    def err_handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"error": {"message": "invalid x-api-key"}},
        )

    bad_provider = create_provider(
        ProviderConnectionSpec(
            provider_id="claude",
            model="claude-sonnet-4-20250514",
            api_key="sk-ant-bad",
        ),
        transport=httpx.MockTransport(err_handler),
    )
    with pytest.raises(LLMProviderError) as exc_info:
        bad_provider.complete(LLMRequest(system_prompt="s", user_prompt="u"))
    assert exc_info.value.status_code == 401
    assert "sk-ant-bad" not in str(exc_info.value)


def test_openai_and_local_ollama_adapters() -> None:
    seen_payloads: list[tuple[str, dict[str, object], httpx.Headers]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append((str(request.url), body, request.headers))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok": true}'}}]},
        )

    transport = httpx.MockTransport(handler)

    openai_prov = create_provider(
        ProviderConnectionSpec(
            provider_id="openai",
            model="gpt-4.1-mini",
            api_key="sk-openai-123",
        ),
        transport=transport,
    )
    openai_prov.complete(LLMRequest(system_prompt="s", user_prompt="u"))
    assert seen_payloads[0][1].get("response_format") == {"type": "json_object"}
    assert seen_payloads[0][2]["authorization"] == "Bearer sk-openai-123"

    # Modelo local (Ollama) sin API key ni response_format forzado
    local_prov = create_provider(
        ProviderConnectionSpec(
            provider_id="local",
            model="qwen2.5:7b",
            base_url="http://127.0.0.1:11434/v1",
        ),
        transport=transport,
    )
    local_prov.complete(LLMRequest(system_prompt="s", user_prompt="u"))
    assert seen_payloads[1][0] == "http://127.0.0.1:11434/v1/chat/completions"
    assert "authorization" not in seen_payloads[1][2]
    assert "response_format" not in seen_payloads[1][1]


class _FakeProvider:
    """Proveedor en memoria para verificar las 3 operaciones pedagógicas del motor."""

    def __init__(self, canned_json: dict[str, object]) -> None:
        self._canned = canned_json
        self.last_request: LLMRequest | None = None

    @property
    def provider_id(self) -> str:
        return "local"

    @property
    def model(self) -> str:
        return "test-math-model"

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.last_request = request
        return LLMResponse(
            content=json.dumps(self._canned, ensure_ascii=False),
            provider_id=self.provider_id,
            model=self.model,
        )


def test_engine_context_hints_and_proof_evaluation() -> None:
    engine = HilbertAgentEngine()

    # 1. Construcción de contexto axiomático (ej. unicidad del 0 en los reales)
    ctx_provider = _FakeProvider(
        {
            "canonical_title": "Unicidad del neutro aditivo $0$ en $\\mathbb{R}$",
            "domain": "Álgebra Real",
            "axioms": [
                "Existencia del neutro aditivo: $\\forall x \\in \\mathbb{R}, x + 0 = x$",
                "Conmutatividad de la suma: $\\forall x, y \\in \\mathbb{R}, x + y = y + x$",
            ],
            "definitions": ["Un elemento $e \\in \\mathbb{R}$ es neutro aditivo si $\\forall x, x + e = x$."],
            "suggested_methods": ["Suponer dos neutros aditivos $0_1, 0_2$ y evaluar $0_1 + 0_2$."],
            "notation_notes": "Denota claramente ambos candidatos como $0_1$ y $0_2$.",
        }
    )
    context: ContextPack = engine.build_context(
        ctx_provider,
        objective="Demostrar la unicidad del 0 en los reales",
    )
    assert context.domain == "Álgebra Real"
    assert len(context.axioms) == 2
    assert ctx_provider.last_request is not None
    assert "Demostrar la unicidad del 0 en los reales" in ctx_provider.last_request.user_prompt

    # 2. Generación de hint progresivo
    hint_provider = _FakeProvider(
        {
            "level": 2,
            "title": "Evalúa la suma de ambos candidatos",
            "hint_markdown": "Considera la expresión $0_1 + 0_2$ y aplica que $0_2$ es neutro.",
            "guiding_question": "¿Qué obtienes si ahora usas la conmutatividad y que $0_1$ también es neutro?",
        }
    )
    hint: HintResponse = engine.generate_hint(
        hint_provider,
        objective="Demostrar la unicidad del 0 en los reales",
        context=context,
        current_draft="Sean $0_1$ y $0_2$ dos neutros aditivos en $\\mathbb{R}$.",
        hint_level=2,
        previous_hints=["Declara dos posibles neutros aditivos."],
    )
    assert hint.level == 2
    assert "$0_1 + 0_2$" in hint.hint_markdown

    # 3. Evaluación paso a paso de la demostración del estudiante
    eval_provider = _FakeProvider(
        {
            "status": "validated",
            "summary_markdown": "Excelente demostración directa: usaste neutro aditivo y conmutatividad sin saltos.",
            "step_feedback": [
                {
                    "step_excerpt": "0_1 = 0_1 + 0_2 = 0_2 + 0_1 = 0_2",
                    "verdict": "valid",
                    "comment_markdown": "Cada igualdad está respaldada por los axiomas de cuerpo de $\\mathbb{R}$.",
                }
            ],
            "axioms_used": ["Neutro aditivo", "Conmutatividad de la suma"],
            "missing_justifications": [],
            "next_action_suggestion": "¿Podrías adaptar exactamente esta misma idea para la unicidad del $1$ multiplicativo?",
        }
    )
    evaluation: ProofEvaluation = engine.evaluate_proof(
        eval_provider,
        objective="Demostrar la unicidad del 0 en los reales",
        context=context,
        student_proof=(
            "Sean $0_1, 0_2 \\in \\mathbb{R}$ neutros aditivos. "
            "Por ser $0_2$ neutro, $0_1 = 0_1 + 0_2$. "
            "Por conmutatividad, $0_1 + 0_2 = 0_2 + 0_1$. "
            "Por ser $0_1$ neutro, $0_2 + 0_1 = 0_2$. Luego $0_1 = 0_2$."
        ),
    )
    assert evaluation.status == "validated"
    assert evaluation.step_feedback[0].verdict == "valid"
