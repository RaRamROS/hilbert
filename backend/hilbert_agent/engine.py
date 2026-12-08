"""Motor aislado del agente instructor de demostraciones matemáticas Hilbert."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from hilbert_agent.open_problems import detect_known_open_problem
from hilbert_agent.providers.base import LLMProvider, LLMRequest
from hilbert_agent.schemas import (
    AgentTuningConfig,
    ContextPack,
    HintResponse,
    ProofEvaluation,
)

DEFAULT_PROMPTS_DIR = Path(__file__).with_name("prompts")

_TEMPLATE_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
_THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)
_FENCED_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)
_TRAILING_COMMA_RE = re.compile(r",\s*([}\]])")
_HEX4_RE = re.compile(r"^[0-9a-fA-F]{4}")
_LATEX_N_CMD_RE = re.compile(
    r"^(?:neq|notin|nabla|nu|neg|ni|nmid|nleq|ngeq|nsubseteq|nsupseteq|nless|ngtr)(?![a-zA-Z])"
)
_LATEX_T_CMD_RE = re.compile(
    r"^(?:times|textbf|textit|textrm|text|tfrac|theta|tau|to|triangle|therefore)(?![a-zA-Z])"
)
_LATEX_R_CMD_RE = re.compile(
    r"^(?:rightarrow|Rightarrow|rho|rfloor|rceil|rangle)(?![a-zA-Z])"
)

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


def repair_llm_json_text(source: str) -> str:
    """Repara escapes de LaTeX (`\\sqrt`, `\\forall`, `\\neq`, `\\underline`), saltos de línea
    literales dentro de strings y comas finales típicos de modelos locales como `qwen2.5:7b`,
    sin corromper barras ya escapadas (`\\\\sqrt`).
    """
    out: list[str] = []
    in_string = False
    i = 0
    n = len(source)

    while i < n:
        ch = source[i]

        if not in_string:
            out.append(ch)
            if ch == '"':
                in_string = True
            i += 1
            continue

        # Dentro de un literal string JSON
        if ch == '"':
            in_string = False
            out.append(ch)
            i += 1
            continue

        if ch == "\n":
            out.append("\\n")
            i += 1
            continue
        if ch == "\r":
            out.append("\\r")
            i += 1
            continue
        if ch == "\t":
            out.append("\\t")
            i += 1
            continue

        if ch == "\\":
            if i + 1 >= n:
                out.append("\\\\")
                i += 1
                continue

            nxt = source[i + 1]
            after_backslash = source[i + 1 :]
            rest = source[i + 2 :]

            # 1. Par ya escapado correctamente (\\, \", \/) -> conservar intacto
            if nxt in {'\\', '"', "/"}:
                out.append("\\")
                out.append(nxt)
                i += 2
                continue

            # 2. Escape unicode \uXXXX vs comando LaTeX (\underline, \uparrow, \upsilon)
            if nxt == "u":
                if _HEX4_RE.match(rest):
                    out.append("\\u")
                    i += 2
                else:
                    out.append("\\\\")
                    i += 1
                continue

            # 3. \b y \f seguidos de letras son comandos LaTeX (\forall, \frac, \mathbb, \beta, \binom)
            if nxt in {"b", "f"}:
                if rest and rest[0].isalpha():
                    out.append("\\\\")
                    i += 1
                else:
                    out.append("\\")
                    out.append(nxt)
                    i += 2
                continue

            # 4. \n, \r, \t: distinguir comandos LaTeX (\neq, \notin, \times, \text, \rightarrow) de escapes JSON
            if nxt == "n" and _LATEX_N_CMD_RE.match(after_backslash):
                out.append("\\\\")
                i += 1
                continue
            if nxt == "t" and _LATEX_T_CMD_RE.match(after_backslash):
                out.append("\\\\")
                i += 1
                continue
            if nxt == "r" and _LATEX_R_CMD_RE.match(after_backslash):
                out.append("\\\\")
                i += 1
                continue

            if nxt in {"n", "r", "t"}:
                out.append("\\")
                out.append(nxt)
                i += 2
                continue

            # 5. Cualquier otra barra simple (\sqrt, \in, \exists, \implies, \gcd, \{, \}) -> escapar a \\
            out.append("\\\\")
            i += 1
            continue

        out.append(ch)
        i += 1

    return _TRAILING_COMMA_RE.sub(r"\1", "".join(out))


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extrae y decodifica un objeto JSON incluso con bloques `<think>`, markdown o LaTeX sin escapar."""
    cleaned = _THINK_BLOCK_RE.sub("", raw_text).strip()
    if not cleaned:
        raise AgentOutputParseError("El modelo devolvió una cadena vacía.")

    candidates: list[str] = []

    for match in _FENCED_BLOCK_RE.finditer(cleaned):
        inner = match.group(1).strip()
        b_start = inner.find("{")
        b_end = inner.rfind("}")
        if b_start != -1 and b_end > b_start:
            sliced_inner = inner[b_start : b_end + 1]
            if sliced_inner not in candidates:
                candidates.append(sliced_inner)

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        sliced = cleaned[first_brace : last_brace + 1]
        if sliced not in candidates:
            candidates.append(sliced)

    if cleaned.startswith("{") and cleaned not in candidates:
        candidates.append(cleaned)

    if not candidates:
        preview = cleaned[:140].replace("\n", " ")
        raise AgentOutputParseError(
            f"El modelo no devolvió un objeto JSON '{{...}}'. Fragmento recibido: {preview!r}"
        )

    last_error: Exception | None = None
    for candidate in candidates:
        for attempt_text in (candidate, repair_llm_json_text(candidate)):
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
        sys_prompt = self._system_prompt()
        response = provider.complete(
            LLMRequest(
                system_prompt=sys_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
                max_tokens=self._config.max_tokens,
                expect_json=True,
            )
        )

        try:
            payload = extract_json_object(response.content)
            return schema.model_validate(payload)
        except (AgentOutputParseError, ValidationError) as first_err:
            # Un único reintento correctivo para modelos locales de 7B cuando desvían el formato
            repair_prompt = (
                f"{user_prompt}\n\n"
                "IMPORTANTE: Tu intento previo falló al validarse como JSON "
                f"({first_err}). Responde AHORA únicamente con el objeto JSON válido "
                "que empieza con `{` y termina con `}`, sin bloques ``` ni texto extra."
            )
            retry_resp = provider.complete(
                LLMRequest(
                    system_prompt=sys_prompt,
                    user_prompt=repair_prompt,
                    temperature=0.1,
                    max_tokens=self._config.max_tokens,
                    expect_json=True,
                )
            )
            payload = extract_json_object(retry_resp.content)
            try:
                return schema.model_validate(payload)
            except ValidationError as exc:
                raise AgentOutputParseError(
                    f"La respuesta JSON del modelo no cumple el esquema {schema.__name__}: {exc}"
                ) from exc

    def build_context(self, provider: LLMProvider, *, objective: str) -> ContextPack:
        """Genera el marco axiomático, definiciones y clasificación epistémica para un objetivo."""
        cleaned_obj = objective.strip()
        if not cleaned_obj:
            raise ValueError("El objetivo no puede estar vacío.")

        landmark = detect_known_open_problem(cleaned_obj)
        epistemic_note = ""
        if landmark is not None:
            epistemic_note = (
                f"\n\nNOTA VERIFICADA DEL SISTEMA: Este objetivo corresponde a "
                f"'{landmark.name}' (estado: `{landmark.status}`). NO finjas que tiene una "
                f"demostración escolar conocida; proporciona definiciones históricas/contextuales "
                f"rigurosas y mantén `problem_status` en `{landmark.status}`."
            )

        prompt = self._load_prompt(
            "context_builder.md",
            {
                "objective": cleaned_obj,
                "epistemic_note": epistemic_note,
            },
        )
        result = self._invoke_structured(
            provider,
            user_prompt=prompt,
            temperature=self._config.context_temperature,
            schema=ContextPack,
        )

        # Garantiza que incluso con un modelo local 7B los problemas abiertos célebres queden bien marcados
        if landmark is not None:
            result = result.model_copy(
                update={
                    "problem_status": landmark.status,
                    "difficulty_warning": landmark.warning_markdown,
                    "accessible_alternative": (
                        result.accessible_alternative.strip()
                        or landmark.accessible_alternative
                    ),
                }
            )
            # Para conjeturas verificadas usamos siempre la alternativa curada si el modelo repitió el mismo problema
            result = result.model_copy(
                update={"accessible_alternative": landmark.accessible_alternative}
            )

        return result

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
