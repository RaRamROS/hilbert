"""Catálogo determinista de problemas abiertos, Problemas del Milenio e indecidibles clásicos.

Propósito:
Garantizar que incluso cuando el estudiante usa un modelo local pequeño (ej. 7B en Ollama),
Hilbert detecte con 100% de certeza conjeturas abiertas célebres (como la Hipótesis de Riemann,
P vs NP, Collatz o Goldbach), advierta con humor académico que aún no tienen demostración conocida
y sugiera un teorema relacionado accesible a nivel universitario.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

EpistemicStatus = Literal[
    "provable",
    "open_problem",
    "false_statement",
    "independent_or_ill_posed",
]


@dataclass(frozen=True)
class OpenProblemMatch:
    name: str
    status: EpistemicStatus
    warning_markdown: str
    accessible_alternative: str


def _normalize_search_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower())
    no_accents = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", no_accents).strip()


_KNOWN_LANDMARKS: tuple[tuple[tuple[re.Pattern[str], ...], OpenProblemMatch], ...] = (
    # 1. Hipótesis de Riemann (ceros no triviales de zeta / z de Riemann)
    (
        (
            re.compile(r"\briemann\b"),
            re.compile(r"\b(?:ceros?|zeros?|hipotesis|zeta|\bz\s+de\s+riemann|recta|1/2)\b"),
        ),
        OpenProblemMatch(
            name="Hipótesis de Riemann (1859)",
            status="open_problem",
            warning_markdown=(
                "🏛️ **¡Alto ahí, futuro medallista Fields!** Estás intentando demostrar la "
                "**Hipótesis de Riemann**, uno de los 7 *Problemas del Milenio* del Clay Mathematics "
                "Institute (con recompensa de US\\$1,000,000 y abierto desde 1859). Nadie en la "
                "humanidad tiene todavía una demostración aceptada — tal vez está un poquito fuera de "
                "nuestra liga por hoy 😄. Puedes explorar su contexto abajo o practicar un resultado "
                "clásico sobre la serie de Riemann:"
            ),
            accessible_alternative=(
                "Demostrar que la serie armónica $\\sum_{n=1}^{\\infty} \\frac{1}{n}$ diverge "
                "(polo de $\\zeta(s)$ en $s = 1$)"
            ),
        ),
    ),
    # 2. P vs NP
    (
        (
            re.compile(r"\bp\s*(?:=|!=|\\neq|vs\.?|versus|igual\s+a|distinto\s+de)\s*np\b"),
        ),
        OpenProblemMatch(
            name="Problema P versus NP",
            status="open_problem",
            warning_markdown=(
                "🏛️ **Problema del Milenio detectado ($P$ vs $NP$)**. Abierto desde 1971 (Cook-Levin) "
                "y premiado con US\\$1,000,000. Aún no existe demostración conocida de $P = NP$ ni de "
                "$P \\neq NP$. Para entrenar las mismas técnicas de diagonalización en teoría de la "
                "computación, te sugiero este clásico demostrable:"
            ),
            accessible_alternative=(
                "Demostrar por diagonalización que el conjunto de funciones de $\\mathbb{N}$ en "
                "$\\{0, 1\\}$ no es numerable"
            ),
        ),
    ),
    # 3. Conjetura de Collatz (3n + 1)
    (
        (
            re.compile(r"\b(?:collatz|syracuse|3n\s*\+\s*1|hailstone)\b"),
        ),
        OpenProblemMatch(
            name="Conjetura de Collatz ($3n + 1$)",
            status="open_problem",
            warning_markdown=(
                "🏛️ **Conjetura de Collatz ($3n + 1$)**: Paul Erdős dijo célebremente sobre este "
                "problema que *«las matemáticas aún no están maduras para tales preguntas»*. Aunque su "
                "enunciado parece elemental, sigue abierto desde 1937. Prueba antes una propiedad base "
                "de paridad:"
            ),
            accessible_alternative=(
                "Demostrar que si $n \\in \\mathbb{Z}$ es impar, entonces $3n + 1$ es par"
            ),
        ),
    ),
    # 4. Conjetura fuerte de Goldbach
    (
        (
            re.compile(r"\bgoldbach\b"),
        ),
        OpenProblemMatch(
            name="Conjetura de Goldbach (1742)",
            status="open_problem",
            warning_markdown=(
                "🏛️ **Conjetura de Goldbach**: Propuesta en 1742 en una carta a Euler, sigue sin "
                "demostración completa después de casi tres siglos. Si quieres entrenar teoría "
                "multiplicativa de números primos dentro de nuestra liga:"
            ),
            accessible_alternative="Demostrar que existen infinitos números primos (Teorema de Euclides)",
        ),
    ),
    # 5. Goldbach enunciado sin nombrarlo ("todo par mayor que 2 es suma de dos primos")
    (
        (
            re.compile(r"\b(?:todo|cada)\s+(?:numero\s+)?(?:entero\s+)?par\b"),
            re.compile(r"\bsuma\s+de\s+dos\s+(?:numeros\s+)?primos\b"),
        ),
        OpenProblemMatch(
            name="Conjetura Fuerte de Goldbach (1742)",
            status="open_problem",
            warning_markdown=(
                "🏛️ **¡Esa es la Conjetura Fuerte de Goldbach!** Aunque su enunciado es bellísimo y "
                "simple, lleva abierta desde 1742 y está fuera del alcance de las técnicas actuales. "
                "Te propongo empezar por un pilar clásico de los números primos:"
            ),
            accessible_alternative="Demostrar que existen infinitos números primos (Teorema de Euclides)",
        ),
    ),
    # 6. Primos gemelos
    (
        (
            re.compile(r"\binfinitos\s+(?:numeros\s+)?primos\s+gemelos\b|\bconjetura\s+de\s+(?:los\s+)?primos\s+gemelos\b"),
        ),
        OpenProblemMatch(
            name="Conjetura de los Primos Gemelos",
            status="open_problem",
            warning_markdown=(
                "🏛️ **Conjetura de los Primos Gemelos**: A pesar de los grandes avances de Yitang Zhang "
                "y James Maynard sobre brechas acotadas entre primos, demostrar que existen infinitos "
                "pares $(p, p+2)$ primos sigue siendo un problema abierto."
            ),
            accessible_alternative=(
                "Demostrar que para todo $n \\in \\mathbb{N}$ existen $n$ enteros compuestos consecutivos"
            ),
        ),
    ),
    # 7. Navier-Stokes / Yang-Mills / Hodge / Birch y Swinnerton-Dyer
    (
        (
            re.compile(r"\b(?:navier-stokes|yang-mills|conjetura\s+de\s+hodge|swinnerton-dyer)\b"),
        ),
        OpenProblemMatch(
            name="Problema del Milenio (Clay Mathematics Institute)",
            status="open_problem",
            warning_markdown=(
                "🏛️ **Problema del Milenio detectado**: Este enunciado forma parte de los grandes "
                "problemas abiertos del Clay Mathematics Institute y aún no posee demostración "
                "conocida. Te recomendamos elegir un teorema clásico de análisis o álgebra lineal."
            ),
            accessible_alternative=(
                "Demostrar la desigualdad de Cauchy-Schwarz en $\\mathbb{R}^n$"
            ),
        ),
    ),
    # 8. Hipótesis del Continuo en ZFC (independiente / indecidible)
    (
        (
            re.compile(r"\bhipotesis\s+del\s+continuo\b"),
        ),
        OpenProblemMatch(
            name="Hipótesis del Continuo (Gödel 1940 / Cohen 1963)",
            status="independent_or_ill_posed",
            warning_markdown=(
                "🧭 **Enunciado independiente de ZFC**: Kurt Gödel (1940) y Paul Cohen (1963) "
                "demostraron que la *Hipótesis del Continuo* no se puede demostrar ni refutar a partir "
                "de los axiomas estándar de conjuntos (ZFC). Lo que sí podemos demostrar con elegancia "
                "es el teorema de Cantor que originó la pregunta:"
            ),
            accessible_alternative=(
                "Demostrar el Teorema de Cantor: no existe función sobreyectiva de un conjunto $A$ "
                "en su conjunto potencia $\\mathcal{P}(A)$"
            ),
        ),
    ),
)


def detect_known_open_problem(objective: str) -> OpenProblemMatch | None:
    """Devuelve información curada si el objetivo coincide con un problema abierto o indecidible célebre."""
    norm = _normalize_search_text(objective)
    if not norm:
        return None

    for patterns, match_info in _KNOWN_LANDMARKS:
        if all(p.search(norm) for p in patterns):
            return match_info
    return None
