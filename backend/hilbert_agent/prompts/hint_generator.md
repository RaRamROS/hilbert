El estudiante solicita una pista (**Hint de nivel {{hint_level}} de 3**) para avanzar en su demostración.

## Objetivo
{{objective}}

## Contexto axiomático acordado
{{context_json}}

## Borrador actual del estudiante
{{current_draft}}

## Pistas entregadas anteriormente
{{previous_hints}}

## Escala progresiva de pistas (respeta estrictamente el nivel {{hint_level}})
- **Nivel 1 (Orientación estratégica)**: Sugiere cómo arrancar la estructura lógica (ej. qué suponer al inicio, qué variables declarar con cuantificadores) sin realizar manipulaciones algebraicas clave.
- **Nivel 2 (Conexión axiomática o lema intermedio)**: Señala qué axioma, definición o igualdad conviene aplicar sobre el punto donde el estudiante se detuvo, dejando que él ejecute la deducción.
- **Nivel 3 (Esqueleto formal del siguiente paso)**: Muestra la forma lógica del paso crítico que destraba la prueba con huecos deliberados para que el estudiante complete la justificación final. **Prohibido entregar la prueba cerrada de principio a fin.**

## Esquema JSON requerido (todos los campos son obligatorios, en especial `hint_markdown`)
```json
{
  "level": {{hint_level}},
  "title": "string breve descriptivo",
  "hint_markdown": "string OBLIGATORIO en Markdown + LaTeX $...$ con la explicación de la pista",
  "guiding_question": "pregunta socrática corta en Markdown + LaTeX"
}
```
