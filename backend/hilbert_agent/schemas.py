"""Contratos de datos puros del núcleo aislado `hilbert_agent`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

PedagogicalLevel = Literal["introductorio", "intermedio", "analisis_formal"]
ProofVerdict = Literal["validated", "incomplete", "flawed"]
StepVerdict = Literal["valid", "gap", "error"]


class AgentTuningConfig(BaseModel):
    """Parámetros de ajuste fino del agente cargables desde JSON sin tocar código."""

    pedagogical_level: PedagogicalLevel = "intermedio"
    context_temperature: float = Field(default=0.25, ge=0.0, le=1.5)
    hint_temperature: float = Field(default=0.4, ge=0.0, le=1.5)
    evaluation_temperature: float = Field(default=0.15, ge=0.0, le=1.5)
    max_tokens: int = Field(default=2048, ge=256, le=16384)
    timeout_seconds: float = Field(default=60.0, gt=1.0, le=300.0)

    @classmethod
    def load_default(cls) -> AgentTuningConfig:
        config_path = Path(__file__).with_name("agent_config.json")
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        return cls.model_validate(raw)


class ContextPack(BaseModel):
    """Marco axiomático y contextual para encarar una demostración sin resolverla."""

    canonical_title: str = Field(
        description="Enunciado formal breve y limpio del objetivo."
    )
    domain: str = Field(
        description="Área matemática principal (ej. Álgebra Real, Teoría de Números)."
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


class HintResponse(BaseModel):
    """Pista gradual adaptada al progreso del estudiante."""

    level: int = Field(ge=1, le=3)
    title: str
    hint_markdown: str = Field(
        description="Contenido de la pista en Markdown + LaTeX sin regalar la demostración completa."
    )
    guiding_question: str = Field(
        default="",
        description="Pregunta socrática breve para activar el siguiente paso del estudiante.",
    )


class StepFeedback(BaseModel):
    """Observación puntual sobre un fragmento o paso de la demostración del estudiante."""

    step_excerpt: str = Field(
        description="Cita breve del paso o afirmación evaluada."
    )
    verdict: StepVerdict = Field(
        description="'valid' si es riguroso, 'gap' si falta justificación, 'error' si es falso/inválido."
    )
    comment_markdown: str = Field(
        description="Explicación matemática constructiva en Markdown + LaTeX."
    )


class ProofEvaluation(BaseModel):
    """Evaluación formal estructurada de la demostración redactada por el estudiante."""

    status: ProofVerdict = Field(
        description="'validated' solo si es completa y sin saltos lógicos; 'incomplete' o 'flawed' en otro caso."
    )
    summary_markdown: str = Field(
        description="Síntesis general del rigor y validez de la demostración en Markdown + LaTeX."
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
