Analiza el siguiente objetivo de demostración matemática y prepara el **marco contextual y axiomático** para que el estudiante pueda redactar su prueba.

## Objetivo del estudiante
{{objective}}

## Instrucciones
- Identifica el dominio matemático apropiado.
- Enumera los **axiomas** o propiedades estructurales que el estudiante debe o puede emplear (por ejemplo, si el objetivo es demostrar la unicidad del $0$ en $\mathbb{R}$, indica explícitamente el axioma de existencia de neutro aditivo y la conmutatividad de la suma en $\mathbb{R}$, sin combinar los pasos que resuelven la prueba).
- Enumera las **definiciones formales** previas necesarias (por ejemplo, definición de número racional $x \in \mathbb{Q} \iff \exists p, q \in \mathbb{Z}, q \neq 0, \gcd(p,q)=1$ tal que $x = p/q$).
- Sugiere 1 a 3 estrategias o métodos viables (ej. *Reducción al absurdo*, *Demostración directa asumiendo dos elementos neutros*, *Inducción matemática*) **sin desarrollar la demostración**.

## Esquema JSON requerido
```json
{
  "canonical_title": "string",
  "domain": "string",
  "axioms": ["string con Markdown y LaTeX $...$"],
  "definitions": ["string con Markdown y LaTeX $...$"],
  "suggested_methods": ["string"],
  "notation_notes": "string"
}
```
