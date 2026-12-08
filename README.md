# Hilbert — Agente Instructor de Demostraciones Matemáticas

**Hilbert** es una aplicación local impulsada por un agente socrático de IA diseñada para **enseñar a estudiantes a redactar demostraciones matemáticas rigurosas** sin regalarles la respuesta.

- **Interfaz en 3 secciones (Vue 3 + KaTeX, mínimas dependencias externas)**:
  1. **Sección Superior (Objetivo)**: Define qué deseas demostrar (ej. *"Demostrar que $\sqrt{2}$ es irracional"* o *"Demostrar la unicidad del $0$ en $\mathbb{R}$"*), con detección automática en SQLite si el teorema ya fue demostrado anteriormente.
  2. **Sección Izquierda (Contexto y Hints)**: Presenta los axiomas permitidos, definiciones previas, métodos sugeridos y pistas progresivas bajo demanda (Niveles `1 → 2 → 3`).
  3. **Sección Inferior-Derecha (Demostración y Evaluación)**: Editor Markdown + LaTeX con sugerencias matemáticas, previsualización en tiempo real con KaTeX, guardado de borradores y evaluación rigurosa paso a paso.
- **Multi-proveedor**: Conecta tu cuenta/API de **Google Gemini** (API Key u OAuth 2.0 PKCE Desktop), **Anthropic Claude**, **OpenAI ChatGPT** o **Modelos Locales** (Ollama, LM Studio, llama.cpp, vLLM).
- **Seguridad local**: Las API keys y tokens OAuth se cifran en reposo con **AES-256-GCM** usando una llave maestra con permisos `0600` fuera del repositorio (`~/.config/hilbert/master.key`) y **jamás** viajan de regreso al navegador.
- **Agente 100% aislado (`backend/hilbert_agent/`)**: Fácil de tunear editando archivos Markdown y JSON sin tocar FastAPI ni SQLite.

Consulta la arquitectura detallada en [`SPEC.md`](./SPEC.md) y las reglas de colaboración en [`CONTEXT.md`](./CONTEXT.md).

---

## 1. Requisitos de Instalación

- **Python**: `3.13+` (mínimo `3.12+`) con el módulo `venv` del sistema para crear el entorno aislado `hilbert-backend`.
  - En Debian / Ubuntu:
    ```bash
    sudo apt update && sudo apt install -y python3 python3-venv python3.13-venv
    ```
- **Node.js**: `22.x LTS` o superior (incluye `npm`).

---

## 2. Instalación Rápida

Clona el repositorio y ejecuta el script unificado que crea el entorno aislado `backend/hilbert-backend` e instala las dependencias mínimas del frontend (`vue` + `katex`):

```bash
./scripts/setup.sh
```

---

## 3. Ejecución Local

### Opción A — Modo aplicación en un solo puerto (`http://127.0.0.1:8000`)
Compila la interfaz Vue 3 y sirve toda la aplicación desde FastAPI:

```bash
./scripts/start.sh
```

### Opción B — Modo desarrollo con recarga en vivo (`Vite :5173` + `FastAPI :8000`)

```bash
./scripts/dev.sh
```

Abre `http://127.0.0.1:5173` (en modo desarrollo) o `http://127.0.0.1:8000` (en modo `start.sh`).

---

## 4. Configuración de Proveedores de IA

Haz clic en **⚙️ Configurar Cuentas / APIs** en la esquina superior derecha:

- **Modelos Locales (Ollama / LM Studio)**:
  - Por defecto apunta a `http://127.0.0.1:11434/v1` (Ollama) o `http://127.0.0.1:1234/v1` (LM Studio). Elige cualquier modelo instalado localmente (ej. `qwen2.5:7b`, `deepseek-r1:8b`, `llama3.1:8b`).
- **Google Gemini**:
  - **API Key**: Pega tu clave de Google AI Studio (se envía por cabecera `x-goog-api-key` y se guarda cifrada con `AES-256-GCM`).
  - **OAuth 2.0 PKCE**: Si dispones de un *OAuth Client ID* de tipo *Desktop App* en Google Cloud Console con redirect loopback autorizado, despliega la sección OAuth en el modal para autenticarte con flujo PKCE.
- **Anthropic Claude / OpenAI ChatGPT**:
  - Ingresa tu API Key correspondiente y elige el modelo deseado.

---

## 5. Cómo Tunear el Agente (`hilbert_agent`)

El núcleo pedagógico está completamente aislado en `backend/hilbert_agent/`:

- **Parámetros (`pedagogical_level`, temperaturas, `max_tokens`)**: [`backend/hilbert_agent/agent_config.json`](./backend/hilbert_agent/agent_config.json)
- **Identidad y reglas socráticas**: [`backend/hilbert_agent/prompts/system_base.md`](./backend/hilbert_agent/prompts/system_base.md)
- **Generador de axiomas y contexto**: [`backend/hilbert_agent/prompts/context_builder.md`](./backend/hilbert_agent/prompts/context_builder.md)
- **Generador de pistas graduales (Niveles 1–3)**: [`backend/hilbert_agent/prompts/hint_generator.md`](./backend/hilbert_agent/prompts/hint_generator.md)
- **Evaluador riguroso de demostraciones**: [`backend/hilbert_agent/prompts/proof_evaluator.md`](./backend/hilbert_agent/prompts/proof_evaluator.md)

---

## 6. Ejecución de Pruebas

```bash
# Suite del backend y agente aislado (20 tests: bóveda AES-GCM, SQLite, aislamiento AST, OAuth PKCE y E2E)
./backend/hilbert-backend/bin/pytest -v backend/tests

# Pruebas de seguridad anti-XSS y renderizado KaTeX + chequeo de tipos Vue 3
cd frontend && npm test && npm run typecheck
```
