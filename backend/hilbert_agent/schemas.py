"""Contratos de datos puros del núcleo aislado `hilbert_agent`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from hilbert_agent.open_problems import EpistemicStatus

PedagogicalLevel = Literal["introductorio", "intermedio", "analisis_formal"]
ProofVerdict = Literal["validated", "incomplete", "flawed"]
StepVerdict = Literal["valid", "gap", "error"]


def _first_non_empty_str(data: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


class AgentTuningConfig(BaseModel):
    """Parámetros de ajuste fino del agente cargables desde JSON sin tocar código."""

    pedagogical_level: PedagogicalLevel = "intermedio"
    context_temperature: float = Field(default=0.25, ge=0.0, le=1.5)
    hint_temperature: float = Field(default=0.4, ge=0.0, le=1.5)
    evaluation_temperature: float = Field(default=0.15, ge=0.0, le=1.5)
    max_tokens: int = Field(default=2048, ge=256, le=16384)
    timeout_seconds: float = Field(default=120.0, gt=1.0, le=300.0)

    @classmethod
    def load_default(cls) -> AgentTuningConfig:
        config_path = Path(__file__).with_name("agent_config.json")
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        return cls.model_validate(raw)


class ContextPack(BaseModel):
    """Marco axiomático, clasificación epistémica y contexto sin resolver la demostración."""

    canonical_title: str = Field(
        default="",
        description="Enunciado formal breve y limpio del objetivo.",
    )
    domain: str = Field(
        default="Matemáticas",
        description="Área matemática principal (ej. Álgebra Real, Teoría de Números).",
    )
    problem_status: EpistemicStatus = Field(
        default="provable",
        description=(
            "'provable' si es un teorema demostrable; 'open_problem' si es una conjetura abierta; "
            "'false_statement' si es falso; 'independent_or_ill_posed' si es indecidible o mal planteado."
        ),
    )
    difficulty_warning: str = Field(
        default="",
        description="Advertencia pedagógica cuando el objetivo es un problema abierto, falso o fuera de liga.",
    )
    accessible_alternative: str = Field(
        default="",
        description="Enunciado alternativo demostrable del mismo tema cuando problem_status != 'provable'.",
    )
    axioms: list[str] = Field(
        default_factory=list,
        description="Axiomas o propiedades base permitidas, escritos con Markdown y LaTeX ($...$).",
    )
    definitions: list[str] = Field(
        default_factory=list,
        description="Definiciones previas indispensables en Markdown y LaTeX.",
    )
    suggested_methods: list[str] = Field(
        default_factory=list,
        description="Estrategias posibles (ej. Reducción al absurdo, Inducción, Directa) sin desarrollar la prueba.",
    )
    notation_notes: str = Field(
        default="",
        description="Convenciones de notación recomendadas para la redacción.",
    )

    @field_validator("problem_status", mode="before")
    @classmethod
    def _normalize_problem_status(cls, value: Any) -> str:
        norm = str(value or "provable").strip().lower()
        if norm in {"open_problem", "open", "conjecture", "unsolved", "abierto", "conjetura"}:
            return "open_problem"
        if norm in {"false_statement", "false", "falso", "refutable", "disprovable"}:
            return "false_statement"
        if norm in {
            "independent_or_ill_posed",
            "independent",
            "undecidable",
            "ill_posed",
            "indecidible",
            "independiente",
        }:
            return "independent_or_ill_posed"
        return "provable"


class HintResponse(BaseModel):
    """Pista gradual adaptada al progreso del estudiante (tolerante a alias de modelos 7B)."""

    level: int = Field(default=1, ge=1, le=3)
    title: str = Field(default="Pista socrática")
    hint_markdown: str = Field(
        description="Contenido de la pista en Markdown + LaTeX sin regalar la demostración completa."
    )
    guiding_question: str = Field(
        default="",
        description="Pregunta socrática breve para activar el siguiente paso del estudiante.",
    )

    @model_validator(mode="before")
    @classmethod
    def _coerce_7b_hint_aliases(cls, raw: Any) -> Any:
        if not isinstance(raw, dict):
            return raw
        data = dict(raw)
        if not _first_non_empty_str(data, ("hint_markdown",)):
            alias_text = _first_non_empty_str(
                data,
                (
                    "hint",
                    "pista",
                    "pista_markdown",
                    "content",
                    "hint_text",
                    "markdown",
                    "explanation",
                    "description",
                    "message",
                    "text",
                ),
            )
            if alias_text:
                data["hint_markdown"] = alias_text
            else:
                # Si un modelo 7B solo devolvió `title` y `guiding_question` sin `hint_markdown`
                fallback = _first_non_empty_str(data, ("guiding_question", "question", "title"))
                if fallback:
                    data["hint_markdown"] = fallback

        if not _first_non_empty_str(data, ("guiding_question",)):
            q_alias = _first_non_empty_str(
                data,
                ("question", "pregunta", "pregunta_guia", "socratic_question"),
            )
            if q_alias:
                data["guiding_question"] = q_alias
        return data

    @field_validator("level", mode="before")
    @classmethod
    def _clamp_level(cls, value: Any) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return 1
        return min(max(parsed, 1), 3)


class StepFeedback(BaseModel):
    """Observación puntual sobre un fragmento o paso de la demostración del estudiante."""

    step_excerpt: str = Field(
        default="",
        description="Cita breve del paso o afirmación evaluada.",
    )
    verdict: StepVerdict = Field(
        default="gap",
        description="'valid' si es riguroso, 'gap' si falta justificación, 'error' si es falso/inválido.",
    )
    comment_markdown: str = Field(
        default="",
        description="Explicación matemática constructiva en Markdown + LaTeX.",
    )

    @model_validator(mode="before")
    @classmethod
    def _coerce_step_aliases(cls, raw: Any) -> Any:
        if not isinstance(raw, dict):
            return raw
        data = dict(raw)
        if not _first_non_empty_str(data, ("step_excerpt",)):
            data["step_excerpt"] = _first_non_empty_str(
                data, ("step", "excerpt", "paso", "fragment", "quote")
            )
        if not _first_non_empty_str(data, ("comment_markdown",)):
            data["comment_markdown"] = _first_non_empty_str(
                data, ("comment", "feedback", "comentario", "explanation", "text")
            )
        return data

    @field_validator("verdict", mode="before")
    @classmethod
    def _normalize_step_verdict(cls, value: Any) -> str:
        norm = str(value or "").strip().lower()
        if norm in {"valid", "ok", "correct", "correcto", "valido", "válido"}:
            return "valid"
        if norm in {"error", "invalid", "incorrect", "flawed", "false", "incorrecto"}:
            return "error"
        return "gap"


class ProofEvaluation(BaseModel):
    """Evaluación formal estructurada de la demostración redactada por el estudiante."""

    status: ProofVerdict = Field(
        default="incomplete",
        description="'validated' solo si es completa y sin saltos lógicos; 'incomplete' o 'flawed' en otro caso.",
    )
    summary_markdown: str = Field(
        default="",
        description="Síntesis general del rigor y validez de la demostración en Markdown + LaTeX.",
    )
    step_feedback: list[StepFeedback] = Field(default_factory=list)
    axioms_used: list[str] = Field(
        default_factory=list,
        description="Axiomas, definiciones o lemas identificados como bien aplicados.",
    )
    missing_justifications: list[str] = Field(
        default_factory=list,
        description="Pasos, cuantificadores o hipótesis que aún requieren justificación explícita.",
    )
    next_action_suggestion: str = Field(
        default="",
        description="Orientación socrática sobre qué corregir o, si ya fue validada, una reflexión/extensión opcional.",
    )

    @model_validator(mode="before")
    @classmethod
    def _coerce_evaluation_aliases(cls, raw: Any) -> Any:
        if not isinstance(raw, dict):
            return raw
        data = dict(raw)
        if not _first_non_empty_str(data, ("summary_markdown",)):
            data["summary_markdown"] = _first_non_empty_str(
                data,
                ("summary", "resumen", "feedback", "explanation", "comment_markdown"),
            )
        if not _first_non_empty_str(data, ("next_action_suggestion",)):
            data["next_action_suggestion"] = _first_non_empty_str(
                data, ("next_step", "suggestion", "sugerencia", "next_action")
            )
        return data

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_proof_status(cls, value: Any) -> str:
        norm = str(value or "").strip().lower()
        if norm in {"validated", "valid", "correct", "solved", "validada", "correcta"}:
            return "validated"
        if norm in {"flawed", "error", "invalid", "incorrect", "incorrecta", "con_errores"}:
            return "flawed"
        return "incomplete"
