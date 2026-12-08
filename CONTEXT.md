# CONTEXT — Guía para Colaboradores y Agentes de IA

Este documento resume el contexto operativo, las decisiones arquitectónicas y el protocolo de trabajo del proyecto **Hilbert** para que cualquier persona o asistente de IA pueda colaborar sin romper invariantes.

---

## 1. ¿Qué es Hilbert?
Un tutor local de demostraciones matemáticas. El estudiante define un objetivo (ej. *"Demostrar que $\sqrt{2}$ es irracional"*), recibe axiomas/contexto y pistas graduales a la izquierda, redacta su demostración en Markdown + LaTeX con previsualización en vivo abajo a la derecha, y solicita una evaluación rigurosa al agente usando su propia cuenta/API de **Google Gemini**, **Claude**, **ChatGPT** o **modelos locales** (Ollama / LM Studio).

La fuente de verdad funcional y técnica es [`SPEC.md`](./SPEC.md). **Cualquier cambio de alcance o arquitectura debe reflejarse primero en `SPEC.md`.**

---

## 2. Reglas Estrictas de Flujo de Trabajo (Git & SDD)

1. **Spec-Driven Development (SDD)**: Trabajamos fase por fase según la tabla de la Sección 8 de [`SPEC.md`](./SPEC.md). No mezclar tareas de fases futuras en la fase actual para garantizar **commits atómicos** fáciles de revertir.
2. **PROHIBIDO ejecutar `git commit` automáticamente**: Los asistentes/agentes preparan y verifican el código con tests, muestran `git status` / resumen de archivos y **sugieren el texto del commit**, esperando a que el mantenedor haga el commit manualmente.
3. **PROHIBIDO ejecutar `git push`**: Todos los pushes se revisan primero y se ejecutan de manera manual por el mantenedor.
4. **Idioma**: Documentación (`SPEC.md`, `CONTEXT.md`), interfaz de usuario y mensajes de commit sugeridos se redactan en **español** (siguiendo formato *Conventional Commits*, ej. `feat(agent): ...`).

---

## 3. Invariantes de Arquitectura y Seguridad

1. **Aislamiento total de `backend/hilbert_agent/`**:
   - Este paquete **no debe importar** `fastapi`, `sqlite3` ni módulos de `backend/app/`.
   - Recibe objetos de dominio puros y una instancia de `LLMProvider`.
   - Todos los prompts viven en archivos separados dentro de `backend/hilbert_agent/prompts/*.md` para que cualquiera pueda afinar el comportamiento pedagógico sin modificar lógica Python.
2. **Mínimas dependencias externas**:
   - **Frontend (Vue 3)**: Solo `vue` y `katex` como dependencias de producción. Usar Vue 3 Composition API nativa para el estado y CSS Grid / Custom Properties nativo para el diseño en 3 secciones. No instalar librerías pesadas de UI, estado o Markdown si unas decenas de líneas bien probadas lo resuelven con seguridad.
   - **Backend (Python 3.13)**: Usar `sqlite3` nativo de la librería estándar y `httpx` para hablar directamente con las APIs REST de Gemini, Anthropic, OpenAI y servidores locales compatibles, evitando instalar 4 SDKs propietarios pesados.
3. **Seguridad de API Keys y Tokens OAuth**:
   - Nunca guardar credenciales en texto plano en SQLite, `.env` versionados ni `localStorage` del navegador.
   - Todo secreto se cifra con **AES-256-GCM** (`backend/app/security/vault.py`) usando una clave maestra almacenada fuera del repositorio (`~/.config/hilbert/master.key`, permisos `0600`).
   - Ningún endpoint HTTP devuelve jamás una API key o token al cliente web.
4. **Seguridad en renderizado Markdown + LaTeX**:
   - Escapar siempre el HTML del usuario antes de transformar formato básico Markdown y delegar las expresiones matemáticas a `katex.renderToString(..., { throwOnError: false, trust: false })` para impedir XSS.

---

## 4. Estado Actual de las Fases

- [x] **Fase 0**: Definición de `SPEC.md`, `CONTEXT.md` y `.gitignore`.
- [x] **Fase 1**: Entorno aislado `hilbert-backend`, persistencia SQLite + deduplicación de demostraciones logradas + bóveda `AES-256-GCM`.
- [x] **Fase 2**: Núcleo aislado `hilbert_agent/` + prompts tuneables + adaptadores Gemini / Claude / OpenAI / Local.
- [x] **Fase 3**: API FastAPI + flujo OAuth 2.0 PKCE loopback.
- [x] **Fase 4**: UI en Vue 3 (3 secciones) + renderizador Markdown/KaTeX + sugerencias matemáticas.
- [x] **Fase 5**: Integración E2E, borradores, experiencia de reutilización de demostraciones logradas, scripts unificados y guía en `README.md` *(pendiente de revisión y commit manual)*.

*(Actualizar este checklist en cada fase completada para mantener orientados a futuros colaboradores).*
