"""Motor aislado del agente instructor de demostraciones matemáticas Hilbert."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from hilbert_agent.providers.base import LLMProvider, LLMRequest
from hilbert_agent.schemas import (
    AgentTuningConfig,
    ContextPack,
    HintResponse,
    ProofEvaluation,
)

DEFAULT_PROMPTS_DIR = Path(__file__).with_name("prompts")

_TEMPLATE_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)
_UNESCAPED_LATEX_BACKSLASH_RE = re.compile(r'\\(?!["\\/bfnrtu])')

TModel = TypeVar("TModel", bound=BaseModel)


class AgentOutputParseError(Exception):
    """Error cuando la salida del LLM no cumple el contrato JSON esperado."""


def render_prompt_template(template: str, variables: dict[str, Any]) -> str:
    """Reemplaza tokens `{{clave}}` sin colisionar con llaves de LaTeX (`\\sqrt{2}`) o JSON."""

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in variables:
            raise KeyError(f"Variable de plantilla faltante en prompt: '{key}'")
        return str(variables[key])

    return _TEMPLATE_VAR_RE.sub(_replace, template)


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extrae y decodifica un objeto JSON incluso si un modelo local añade bloques markdown."""
    cleaned = raw_text.strip()
    if not cleaned:
        raise AgentOutputParseError("El modelo devolvió una cadena vacía.")

    candidates: list[str] = [cleaned]

    fenced = _FENCED_JSON_RE.search(cleaned)
    if fenced:
        candidates.insert(0, fenced.group(1).strip())

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        sliced = cleaned[first_brace : last_brace + 1]
        if sliced not in candidates:
            candidates.append(sliced)

    last_error: Exception | None = None
    for candidate in candidates:
        for attempt_text in (candidate, _UNESCAPED_LATEX_BACKSLASH_RE.sub(r"\\\\", candidate)):
            try:
                parsed = json.loads(attempt_text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError as exc:
                last_error = exc

    raise AgentOutputParseError(
        f"No se pudo interpretar un objeto JSON válido de la respuesta del modelo: {last_error}"
    )


class HilbertAgentEngine:
    """Orquestador pedagógico puro desacoplado de transporte web y base de datos."""

    def __init__(
        self,
        *,
        config: AgentTuningConfig | None = None,
        prompts_dir: Path | None = None,
    ) -> None:
        self._config = config or AgentTuningConfig.load_default()
        self._prompts_dir = prompts_dir or DEFAULT_PROMPTS_DIR

    @property
    def config(self) -> AgentTuningConfig:
        return self._config

    def _load_prompt(self, filename: str, variables: dict[str, Any]) -> str:
        path = self._prompts_dir / filename
        template = path.read_text(encoding="utf-8")
        return render_prompt_template(template, variables)

    def _system_prompt(self) -> str:
        return self._load_prompt(
            "system_base.md",
            {"pedagogical_level": self._config.pedagogical_level},
        )

    def _invoke_structured(
        self,
        provider: LLMProvider,
        *,
        user_prompt: str,
        temperature: float,
        schema: type[TModel],
    ) -> TModel:
        response = provider.complete(
            LLMRequest(
                system_prompt=self._system_prompt(),
                user_prompt=user_prompt,
                temperature=temperature,
                max_tokens=self._config.max_tokens,
                expect_json=True,
            )
        )
        payload = extract_json_object(response.content)
        try:
            return schema.model_validate(payload)
        except ValidationError as exc:
            raise AgentOutputParseError(
                f"La respuesta JSON del modelo no cumple el esquema {schema.__name__}: {exc}"
            ) from exc

    def build_context(self, provider: LLMProvider, *, objective: str) -> ContextPack:
        """Genera el marco axiomático, definiciones y estrategias sugeridas para un objetivo."""
        cleaned_obj = objective.strip()
        if not cleaned_obj:
            raise ValueError("El objetivo no puede estar vacío.")

        prompt = self._load_prompt("context_builder.md", {"objective": cleaned_obj})
        return self._invoke_structured(
            provider,
            user_prompt=prompt,
            temperature=self._config.context_temperature,
            schema=ContextPack,
        )

    def generate_hint(
        self,
        provider: LLMProvider,
        *,
        objective: str,
        context: ContextPack | dict[str, Any],
        current_draft: str = "",
        hint_level: int = 1,
        previous_hints: list[str] | None = None,
    ) -> HintResponse:
        """Genera una pista progresiva (nivel 1..3) sin revelar la demostración completa."""
        clamped_level = min(max(int(hint_level), 1), 3)
        context_dict = (
            context.model_dump() if isinstance(context, ContextPack) else dict(context)
        )
        prev_formatted = (
            "\n".join(f"- {idx + 1}. {h}" for idx, h in enumerate(previous_hints))
            if previous_hints
            else "(Ninguna pista entregada aún)"
        )
        draft_formatted = (
            current_draft.strip()
            if current_draft and current_draft.strip()
            else "(El estudiante aún no ha comenzado a redactar)"
        )

        prompt = self._load_prompt(
            "hint_generator.md",
            {
                "hint_level": clamped_level,
                "objective": objective.strip(),
                "context_json": json.dumps(context_dict, ensure_ascii=False, indent=2),
                "current_draft": draft_formatted,
                "previous_hints": prev_formatted,
            },
        )
        result = self._invoke_structured(
            provider,
            user_prompt=prompt,
            temperature=self._config.hint_temperature,
            schema=HintResponse,
        )
        if result.level != clamped_level:
            result = result.model_copy(update={"level": clamped_level})
        return result

    def evaluate_proof(
        self,
        provider: LLMProvider,
        *,
        objective: str,
        context: ContextPack | dict[str, Any],
        student_proof: str,
    ) -> ProofEvaluation:
        """Evalúa paso a paso el borrador Markdown + LaTeX del estudiante."""
        cleaned_proof = student_proof.strip()
        if not cleaned_proof:
            raise ValueError("La demostración a evaluar no puede estar vacía.")

        context_dict = (
            context.model_dump() if isinstance(context, ContextPack) else dict(context)
        )
        prompt = self._load_prompt(
            "proof_evaluator.md",
            {
                "objective": objective.strip(),
                "context_json": json.dumps(context_dict, ensure_ascii=False, indent=2),
                "student_proof": cleaned_proof,
            },
        )
        return self._invoke_structured(
            provider,
            user_prompt=prompt,
            temperature=self._config.evaluation_temperature,
            schema=ProofEvaluation,
        )

    def ping_provider(self, provider: LLMProvider) -> bool:
        """Prueba ligera de conectividad con el proveedor configurado."""
        response = provider.complete(
            LLMRequest(
                system_prompt="Responde únicamente con JSON válido.",
                user_prompt='Devuelve {"ok": true}',
                temperature=0.0,
                max_tokens=32,
                expect_json=True,
            )
        )
        data = extract_json_object(response.content)
        return bool(data.get("ok", True))
