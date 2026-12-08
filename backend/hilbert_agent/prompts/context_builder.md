Analiza el siguiente objetivo de demostración matemática y prepara el **marco contextual y axiomático** para que el estudiante pueda redactar su prueba.

## Objetivo del estudiante
{{objective}}
{{epistemic_note}}

## Instrucciones
1. **Clasificación epistémica (`problem_status`)**:
   - Usa `"provable"` si es un teorema matemático verdadero y demostrable.
   - Usa `"open_problem"` si el objetivo es un **problema abierto o conjetura sin demostración conocida** en la matemática actual (ej. Hipótesis de Riemann, $P \neq NP$, Conjetura de Goldbach, Conjetura de Collatz, infinitos primos gemelos). En ese caso explica con simpatía en `difficulty_warning` que sigue abierto para toda la humanidad ("fuera de nuestra liga por ahora") y sugiere en `accessible_alternative` un teorema clásico relacionado que sí sea demostrable por un estudiante.
   - Usa `"false_statement"` si la afirmación es matemáticamente falsa (ej. "todo impar mayor que 1 es primo"), advirtiendo en `difficulty_warning` que conviene buscar un contraejemplo y proponiendo la versión verdadera o refutación en `accessible_alternative`.
   - Usa `"independent_or_ill_posed"` si es indecidible respecto a ZFC (ej. Hipótesis del Continuo) o está mal formulado.
2. Identifica el dominio matemático apropiado.
3. Enumera los **axiomas** o propiedades estructurales que el estudiante debe o puede emplear (por ejemplo, para la unicidad del $0$ en $\mathbb{R}$, indica el axioma de existencia de neutro aditivo y la conmutatividad de la suma en $\mathbb{R}$, sin combinar los pasos que resuelven la prueba).
4. Enumera las **definiciones formales** previas necesarias en Markdown + LaTeX (`$...$`).
5. Sugiere 1 a 3 estrategias o métodos viables **sin desarrollar la demostración**.

## Esquema JSON requerido
```json
{
  "canonical_title": "string",
  "domain": "string",
  "problem_status": "provable | open_problem | false_statement | independent_or_ill_posed",
  "difficulty_warning": "string vacío si problem_status == provable, o advertencia amigable en Markdown + LaTeX",
  "accessible_alternative": "string vacío si problem_status == provable, o objetivo alternativo demostrable",
  "axioms": ["string con Markdown y LaTeX $...$"],
  "definitions": ["string con Markdown y LaTeX $...$"],
  "suggested_methods": ["string"],
  "notation_notes": "string"
}
```
