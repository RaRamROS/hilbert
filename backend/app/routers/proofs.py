"""Endpoints para objetivos matemáticos, contexto axiomático, hints y evaluación."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.dependencies import AppContainer, get_container
from hilbert_agent import AgentOutputParseError, LLMProviderError

router = APIRouter(tags=["proofs"])


class BuildContextRequest(BaseModel):
    objective: str = Field(min_length=3, max_length=1000)
    provider_id: str = Field(default="local")
    model: str | None = None
    refresh: bool = Field(
        default=False,
        description="Si es False y el teorema ya tiene contexto en SQLite, lo reutiliza sin llamar a la API.",
    )


class GenerateHintRequest(BaseModel):
    provider_id: str = Field(default="local")
    model: str | None = None
    current_draft: str = Field(default="", max_length=30000)
    hint_level: int | None = Field(
        default=None,
        ge=1,
        le=3,
        description="Si se omite, avanza automáticamente al siguiente nivel (1 -> 2 -> 3).",
    )


class EvaluateProofRequest(BaseModel):
    provider_id: str = Field(default="local")
    model: str | None = None
    proof_markdown: str = Field(min_length=3, max_length=40000)


class SaveDraftRequest(BaseModel):
    proof_markdown: str = Field(default="", max_length=40000)


@router.get("/api/theorems")
def list_theorems(
    only_solved: bool = Query(default=False),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    records = container.theorems.list_theorems(only_solved=only_solved)
    return {"theorems": [asdict(r) for r in records]}


@router.get("/api/theorems/lookup")
def lookup_theorem(
    objective: str = Query(..., min_length=1),
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    result = container.theorems.lookup(objective)
    return {
        "normalized_key": result.normalized_key,
        "already_solved": bool(result.exact_match and result.exact_match.is_solved),
        "exact_match": asdict(result.exact_match) if result.exact_match else None,
        "validated_attempt": (
            asdict(result.validated_attempt) if result.validated_attempt else None
        ),
        "similar_solved": [asdict(item) for item in result.similar_solved],
    }


@router.get("/api/theorems/{theorem_id}")
def get_theorem_detail(
    theorem_id: int,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    theorem = container.theorems.get_by_id(theorem_id)
    if theorem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el objetivo con id={theorem_id}.",
        )
    hints = container.theorems.list_hints(theorem_id)
    attempts = container.theorems.list_attempts(theorem_id)
    validated = container.theorems.get_validated_attempt(theorem_id)
    return {
        "theorem": asdict(theorem),
        "hints": [asdict(h) for h in hints],
        "attempts": [asdict(a) for a in attempts],
        "validated_attempt": asdict(validated) if validated else None,
    }


@router.post("/api/theorems/context")
def build_or_reuse_context(
    payload: BuildContextRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    try:
        theorem = container.theorems.get_or_create(payload.objective)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # Si ya cuenta con contexto axiomático persistido y no se pidió regenerarlo, ahorramos llamada LLM
    has_cached_context = bool(theorem.context and theorem.context.get("axioms") is not None and (
        theorem.context.get("axioms") or theorem.context.get("definitions")
    ))
    if has_cached_context and not payload.refresh:
        validated = container.theorems.get_validated_attempt(theorem.id)
        attempts = container.theorems.list_attempts(theorem.id)
        hints = container.theorems.list_hints(theorem.id)
        return {
            "theorem": asdict(theorem),
            "cached": True,
            "hints": [asdict(h) for h in hints],
            "validated_attempt": asdict(validated) if validated else None,
            "latest_attempt": asdict(attempts[0]) if attempts else None,
        }

    provider = container.resolve_llm_provider(
        payload.provider_id,
        model_override=payload.model,
    )
    try:
        context_pack = container.agent.build_context(
            provider,
            objective=theorem.raw_objective,
        )
    except (LLMProviderError, AgentOutputParseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    updated = container.theorems.update_context(
        theorem.id,
        domain=context_pack.domain,
        context=context_pack.model_dump(),
    )
    validated = container.theorems.get_validated_attempt(updated.id)
    attempts = container.theorems.list_attempts(updated.id)
    hints = container.theorems.list_hints(updated.id)
    return {
        "theorem": asdict(updated),
        "cached": False,
        "hints": [asdict(h) for h in hints],
        "validated_attempt": asdict(validated) if validated else None,
        "latest_attempt": asdict(attempts[0]) if attempts else None,
    }


@router.post("/api/theorems/{theorem_id}/draft")
def save_proof_draft(
    theorem_id: int,
    payload: SaveDraftRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    theorem = container.theorems.get_by_id(theorem_id)
    if theorem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el objetivo con id={theorem_id}.",
        )
    attempt = container.theorems.record_attempt(
        theorem_id,
        proof_markdown=payload.proof_markdown,
        status="draft",
    )
    return {"attempt": asdict(attempt)}


@router.post("/api/theorems/{theorem_id}/hints")
def request_theorem_hint(
    theorem_id: int,
    payload: GenerateHintRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    theorem = container.theorems.get_by_id(theorem_id)
    if theorem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el objetivo con id={theorem_id}.",
        )

    existing_hints = container.theorems.list_hints(theorem_id)
    if payload.hint_level is not None:
        target_level = payload.hint_level
    else:
        max_level = max((h.level for h in existing_hints), default=0)
        target_level = min(max_level + 1, 3)

    provider = container.resolve_llm_provider(
        payload.provider_id,
        model_override=payload.model,
    )
    try:
        hint = container.agent.generate_hint(
            provider,
            objective=theorem.raw_objective,
            context=theorem.context,
            current_draft=payload.current_draft,
            hint_level=target_level,
            previous_hints=[h.hint_markdown for h in existing_hints],
        )
    except (LLMProviderError, AgentOutputParseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    formatted_markdown = (
        f"**{hint.title}**\n\n{hint.hint_markdown}"
        + (f"\n\n*Pregunta guía:* {hint.guiding_question}" if hint.guiding_question else "")
    )
    saved_hint = container.theorems.record_hint(
        theorem_id,
        level=hint.level,
        hint_markdown=formatted_markdown,
    )
    return {
        "hint": hint.model_dump(),
        "record": asdict(saved_hint),
    }


@router.post("/api/theorems/{theorem_id}/evaluate")
def evaluate_student_proof(
    theorem_id: int,
    payload: EvaluateProofRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, Any]:
    theorem = container.theorems.get_by_id(theorem_id)
    if theorem is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No existe el objetivo con id={theorem_id}.",
        )

    provider = container.resolve_llm_provider(
        payload.provider_id,
        model_override=payload.model,
    )
    try:
        evaluation = container.agent.evaluate_proof(
            provider,
            objective=theorem.raw_objective,
            context=theorem.context,
            student_proof=payload.proof_markdown,
        )
    except (LLMProviderError, AgentOutputParseError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    attempt = container.theorems.record_attempt(
        theorem_id,
        proof_markdown=payload.proof_markdown,
        status=evaluation.status,
        evaluation=evaluation.model_dump(),
        provider=provider.provider_id,
        model=provider.model,
    )
    refreshed_theorem = container.theorems.get_by_id(theorem_id)
    assert refreshed_theorem is not None
    return {
        "evaluation": evaluation.model_dump(),
        "attempt": asdict(attempt),
        "theorem": asdict(refreshed_theorem),
    }
