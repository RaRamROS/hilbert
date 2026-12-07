Evalúa con rigor matemático y criterio pedagógico la demostración redactada por el estudiante.

## Objetivo a demostrar
{{objective}}

## Contexto y axiomas de referencia
{{context_json}}

## Demostración propuesta por el estudiante (Markdown + LaTeX)
{{student_proof}}

## Criterios de evaluación
1. **Declaración de variables y cuantificadores**: Verifica que todo símbolo introducido esté bien cuantificado y con sus restricciones necesarias (ej. $q \neq 0$, $\gcd(p, q) = 1$).
2. **Encadenamiento deductivo**: Revisa cada implicación paso a paso. Marca como `"valid"` los pasos bien sustentados, `"gap"` cuando la afirmación es verdadera pero salta una justificación o axioma indispensable, y `"error"` cuando hay una falacia lógica, petición de principio (asumir la tesis) o error algebraico.
3. **Condición estricta para `"validated"`**: Asigna `"status": "validated"` **únicamente** si la demostración parte de hipótesis válidas, aplica pasos lógicamente correctos sin huecos esenciales y concluye exactamente el objetivo pedido. Si el borrador está a medias, usa `"incomplete"`; si contiene un error lógico o matemático, usa `"flawed"`.
4. **No regales la solución**: Si el estado es `"incomplete"` o `"flawed"`, explica dónde está la brecha o el error y formula una sugerencia socrática en `next_action_suggestion` sin redactar la prueba corregida completa.

## Esquema JSON requerido
```json
{
  "status": "validated | incomplete | flawed",
  "summary_markdown": "string en Markdown + LaTeX",
  "step_feedback": [
    {
      "step_excerpt": "cita breve del paso del estudiante",
      "verdict": "valid | gap | error",
      "comment_markdown": "observación en Markdown + LaTeX"
    }
  ],
  "axioms_used": ["axiomas o definiciones bien aplicados"],
  "missing_justifications": ["justificaciones o hipótesis faltantes (lista vacía si status == validated)"],
  "next_action_suggestion": "orientación socrática o comentario final"
}
```
