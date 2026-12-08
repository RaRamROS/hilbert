# SPEC — Hilbert: Agente Instructor de Demostraciones Matemáticas (Fase 1 - Local)

- **Estado**: Implementado v1.0 (Fases 0 a 5 completadas)
- **Metodología**: Spec-Driven Development (SDD) con commits atómicos manuales
- **Stack**: Python 3.13 (`FastAPI`, `sqlite3`, `httpx`, `cryptography`) + Vue 3 (`Vite`, `KaTeX`, CSS nativo)

---

## 1. Visión y Principios Pedagógicos

**Hilbert** es una aplicación local impulsada por un agente de IA diseñado para **instruir a estudiantes en la redacción rigurosa de demostraciones matemáticas**, no para resolverles el problema.

### Reglas pedagógicas del agente
1. **Nunca regalar la demostración completa** al dar contexto o pistas (*hints*).
2. **Explicitar las reglas del juego**: Dado un objetivo (ej. *"Demostrar la unicidad del $0$ en $\mathbb{R}$"*), el agente provee el **contexto formal** necesario (axiomas permitidos, definiciones previas y notación estándar).
3. **Pistas graduales bajo demanda**: Los *hints* se entregan por niveles progresivos (idea intuitiva -> estrategia/método -> paso formal clave).
4. **Evaluación rigurosa y constructiva**: Al evaluar el borrador en Markdown + LaTeX del estudiante, el agente verifica validez lógica paso a paso, señala saltos no justificados o axiomas mal aplicados, y solo marca la demostración como **lograda (`validated`)** cuando es matemáticamente sólida.
5. **Memoria local de logros**: Si un objetivo ya fue demostrado con éxito antes, el sistema lo detecta en la base de datos local para evitar repetir trabajo involuntariamente (permitiendo consultar la demostración lograda o iniciar una práctica nueva con otro enfoque, ej. reducción al absurdo vs. directa).

---

## 2. Arquitectura del Sistema

El sistema se divide en tres capas estrictamente desacopladas para garantizar que el agente sea fácil de tunear y que el frontend mantenga dependencias mínimas.

```
hilbert/
├── SPEC.md                     # Especificación funcional y técnica (fuente de verdad)
├── CONTEXT.md                  # Guía de contexto para colaboradores y agentes
├── backend/
│   ├── pyproject.toml          # Dependencias mínimas: fastapi, uvicorn, httpx, cryptography, pydantic
│   ├── hilbert_agent/          # NÚCLEO AISLADO DEL AGENTE (cero imports de FastAPI o SQLite)
│   │   ├── __init__.py
│   │   ├── schemas.py          # Contratos de entrada/salida (Objective, ContextPack, Hint, Evaluation)
│   │   ├── engine.py           # Orquestador del agente (construcción de contexto, hints, evaluación)
│   │   ├── prompts/            # Prompts y rúbricas desacoplados en archivos .md fáciles de tunear
│   │   │   ├── system_base.md
│   │   │   ├── context_builder.md
│   │   │   ├── hint_generator.md
│   │   │   └── proof_evaluator.md
│   │   └── providers/          # Adaptadores LLM vía HTTP puro (httpx), sin SDKs pesados
│   │       ├── base.py         # Protocolo LLMProvider
│   │       ├── gemini.py       # Google Gemini (API Key y Bearer Token OAuth2)
│   │       ├── claude.py       # Anthropic Messages API
│   │       ├── openai_compat.py# OpenAI API + Modelos Locales (Ollama, LM Studio, llama.cpp, vLLM)
│   │       └── registry.py
│   ├── app/                    # Capa de aplicación local (FastAPI + SQLite + Seguridad)
│   │   ├── main.py             # Punto de entrada FastAPI (CORS local estricto)
│   │   ├── config.py           # Rutas locales (~/.config/hilbert/ y datos locales)
│   │   ├── security/
│   │   │   ├── vault.py        # Cifrado AES-256-GCM en reposo para API keys y tokens OAuth
│   │   │   └── oauth.py        # Flujo OAuth 2.0 Authorization Code + PKCE con callback loopback
│   │   ├── db/
│   │   │   ├── connection.py   # Gestión de sqlite3 nativo (WAL mode, foreign keys)
│   │   │   ├── migrations.sql  # Esquema declarativo
│   │   │   └── repositories.py # Acceso a teoremas logrados, intentos y credenciales cifradas
│   │   └── routers/
│   │       ├── proofs.py       # Contexto, hints, evaluación e historial/caché de teoremas
│   │       └── providers.py    # Configuración segura de API keys, OAuth y modelos locales
│   └── tests/
└── frontend/                   # Vue 3 + Vite con mínimas dependencias externas
    ├── package.json            # Solo vue y katex en dependencies (vite/typescript en devDependencies)
    └── src/
        ├── App.vue             # Layout principal en 3 secciones + barra superior
        ├── state/              # Estado reactivo nativo con Vue 3 Composition API (sin Pinia/Vuex)
        ├── utils/
        │   ├── latexMarkdown.ts# Renderizador ligero y seguro de Markdown + KaTeX ($...$ y $$...$$)
        │   └── mathSnippets.ts # Sugerencias rápidas de LaTeX (\forall, \exists, \implies, \sqrt{}, etc.)
        └── components/
            ├── ObjectiveBar.vue    # Sección 1 (Arriba): Input del objetivo + alerta si ya fue demostrado
            ├── ContextHintsPane.vue# Sección 2 (Izquierda): Axiomas/contexto y pistas progresivas
            ├── ProofWorkspace.vue  # Sección 3 (Abajo-Derecha): Editor Markdown+LaTeX, preview y evaluación
            └── ProviderModal.vue   # Configuración de Google, Claude, ChatGPT y modelos locales
```

---

## 3. Especificación de la Interfaz de Usuario (Vue 3 en 3 Secciones)

### Política de dependencias en Frontend
- **Permitidas en runtime**: `vue` (v3.5+) y `katex` (renderizado matemático rápido, determinista y sin ejecución de scripts arbitrarios).
- **Evitadas deliberadamente**: Frameworks CSS (Tailwind/Bootstrap/Vuetify), gestores de estado externos (Pinia/Vuex), routers complejos o editores pesados (Monaco). Se usará CSS Grid/Custom Properties nativos y `textarea` enriquecido con atajos/sugerencias LaTeX.

### Distribución espacial (3 Secciones + Cabecera de Proveedor)

```
+-----------------------------------------------------------------------------------+
| HILBERT                                      [Proveedor activo: Local/Gemini ⚙️]  |
+-----------------------------------------------------------------------------------+
| SECCIÓN 1: OBJETIVO DE DEMOSTRACIÓN                                               |
| [ Ej: Demostrar que \sqrt{2} es irracional                        ] [Iniciar/Ver] |
| (Aviso dinámico si existe en SQLite: "Ya lograste esta demostración el 07/12")    |
+----------------------------------+------------------------------------------------+
| SECCIÓN 2: CONTEXTO Y HINTS      | SECCIÓN 3: ESPACIO DE DEMOSTRACIÓN             |
| (Columna Izquierda)              | (Debajo del objetivo, lado derecho)            |
|                                  |                                                |
| [Contexto Formal / Axiomas]      | [Chips sugerencias: \forall \exists \in \sqrt] |
| - Definición de número racional  | +---------------------+----------------------+ |
| - Lema de paridad en \mathbb{Z}  | | Editor Markdown +   | Vista Previa LaTeX   | |
| - M.C.D(p, q) = 1                | | LaTeX ($...$, $$)   | renderizada en vivo  | |
|                                  | |                     |                      | |
| [Pistas / Hints Progresivos]     | | Supongamos por      | Supongamos por       | |
| - Hint 1: Método sugerido        | | contradicción que   | contradicción que... | |
| - Hint 2: Paso algebraico        | | $\sqrt{2} = p/q$... |                      | |
| [ + Pedir siguiente hint ]       | +---------------------+----------------------+ |
|                                  |                         [ Evaluar Demostración]|
|                                  | ---------------------------------------------- |
|                                  | [Resultado de Evaluación]                      |
|                                  | Estado: En progreso / Validada ✅              |
|                                  | Feedback paso a paso renderizado en LaTeX      |
+----------------------------------+------------------------------------------------+
```

---

## 4. Núcleo Aislado del Agente (`hilbert_agent`)

Para poder tunear prompts, criterios de rigor, temperatura o formato sin tocar la API web ni la base de datos:

1. **Separación de Prompts (`hilbert_agent/prompts/*.md`)**:
   - Cada archivo contiene instrucciones claras con variables de plantilla simples (`{{objective}}`, `{{axioms}}`, `{{student_proof}}`, `{{hint_level}}`).
   - Un archivo de configuración `agent_config.json` (o parámetros por llamada) controla `temperature` (ej. `0.2` para evaluación rigurosa, `0.4` para hints), `max_tokens` y nivel pedagógico (`introductorio`, `intermedio`, `analisis_formal`).
2. **Operaciones puras del Agente**:
   - `build_context(objective) -> ContextPack`: Devuelve título canónico normalizado (para ayudar a detectar duplicados), dominio matemático, axiomas/definiciones recomendadas (en LaTeX) y método(s) posibles sin revelar el desarrollo.
   - `generate_hint(objective, context, current_draft, hint_level, previous_hints) -> Hint`: Genera una pista acotada al nivel solicitado (`1`: orientación general, `2`: conexión con axioma/lema, `3`: esqueleto formal del siguiente paso) considerando lo que el estudiante ya escribió.
   - `evaluate_proof(objective, context, student_proof) -> ProofEvaluation`: Devuelve JSON estructurado con:
     - `status`: `"validated"` | `"incomplete"` | `"flawed"`
     - `summary`: Resumen general en Markdown + LaTeX.
     - `step_feedback`: Lista de observaciones específicas (cita del paso del alumno + acierto o brecha lógica).
     - `axioms_used`: Axiomas/lemas correctamente empleados o faltantes.
     - `next_action_suggestion`: Pregunta socrática si aún no está validada.

---

## 5. Proveedores de IA, Autenticación y Seguridad Local

### 5.1 Proveedores soportados
| Proveedor | Identificador | Métodos de Autenticación | Transporte |
| :--- | :--- | :--- | :--- |
| **Google Gemini** | `google` | API Key (`AIza...`) **o** OAuth 2.0 PKCE (cuenta Google con Client ID propio configurado localmente) | REST (`generativelanguage.googleapis.com`) |
| **Anthropic Claude** | `claude` | API Key (`sk-ant-...`) | REST (`api.anthropic.com/v1/messages`) |
| **OpenAI ChatGPT** | `openai` | API Key (`sk-...`) | REST (`api.openai.com/v1/chat/completions`) |
| **Modelos Locales** | `local` | Sin clave o Bearer opcional + `base_url` configurable (`http://127.0.0.1:11434/v1` para Ollama, `1234` para LM Studio) | REST compatible con OpenAI |

> **Nota sobre OAuth de terceros**: El módulo `oauth.py` implementa el estándar **OAuth 2.0 Authorization Code + PKCE** con servidor callback local (`127.0.0.1`). Está habilitado de forma nativa para proveedores que documentan flujos OAuth para clientes de escritorio (como Google Cloud / Gemini mediante un OAuth Client ID de tipo *Desktop App* del usuario) y diseñado con interfaz extensible por si otros proveedores habilitan OAuth público para aplicaciones locales.

### 5.2 Seguridad de Credenciales (AES-256-GCM en reposo)
- **Clave maestra fuera del repositorio**: Al primer arranque, el backend genera una clave aleatoria criptográficamente segura de 32 bytes guardada en `~/.config/hilbert/master.key` con permisos estrictos de sistema de archivos (`0600`, solo lectura/escritura por el usuario propietario del SO). Opcionalmente admite derivación adicional con `Scrypt` si el usuario define una frase de paso local.
- **Cifrado autenticado**: Cada API key o par de tokens OAuth (`access_token`, `refresh_token`) se cifra individualmente con **AES-256-GCM** y un `nonce` único de 12 bytes por escritura antes de persistirse en SQLite.
- **Frontera estricta Backend -> Frontend**:
  - Ningún endpoint devuelve jamás secretos en texto plano.
  - `GET /api/providers` solo retorna estado (`configured: bool`, `auth_type: "api_key" | "oauth" | "none"`, `masked_preview: "****abcd"`, `default_model`, `base_url`).
  - CORS restringido exclusivamente al origen local de desarrollo/ejecución (`127.0.0.1` / `localhost`).

---

## 6. Base de Datos Ligera (`sqlite3`) y Deduplicación de Demostraciones

Archivo local fuera del árbol versionado (por defecto `~/.local/share/hilbert/hilbert.db`, configurable vía variable de entorno para tests).

### Esquema principal
1. **`theorems`**:
   - `id` (INTEGER PK)
   - `raw_objective` (TEXT): Texto original ingresado.
   - `normalized_key` (TEXT UNIQUE): Clave normalizada (minúsculas, sin espacios superfluos, símbolos LaTeX canonizados básicos, ej. `sqrt(2)` / `\sqrt{2}`) para coincidencia exacta inmediata.
   - `domain` (TEXT): Ej. `Álgebra Real`, `Teoría de Números`.
   - `context_json` (TEXT): Axiomas y definiciones generados/ajustados para no recalcularlos si no se desea.
   - `is_solved` (INTEGER BOOLEAN): `1` cuando cuenta con al menos una demostración con estado `validated`.
   - `solved_at` (TEXT ISO-8601)
   - `created_at` (TEXT ISO-8601)

2. **`proof_attempts`**:
   - `id` (INTEGER PK)
   - `theorem_id` (INTEGER FK -> `theorems.id`)
   - `proof_markdown` (TEXT): Redacción en Markdown + LaTeX del estudiante.
   - `status` (TEXT): `'draft' | 'incomplete' | 'flawed' | 'validated'`.
   - `evaluation_json` (TEXT): Retroalimentación estructurada del agente.
   - `provider` (TEXT) y `model` (TEXT): Trazabilidad de qué modelo evaluó.
   - `created_at` / `updated_at` (TEXT ISO-8601)

3. **`hints_history`**:
   - `id` (INTEGER PK)
   - `theorem_id` (INTEGER FK -> `theorems.id`)
   - `level` (INTEGER)
   - `hint_markdown` (TEXT)
   - `created_at` (TEXT ISO-8601)

4. **`provider_configs`**:
   - `provider_id` (TEXT PK): `'google' | 'claude' | 'openai' | 'local'`
   - `auth_mode` (TEXT): `'api_key' | 'oauth' | 'none'`
   - `encrypted_secret` (BLOB NULL): Secreto cifrado con AES-256-GCM.
   - `nonce` (BLOB NULL): Nonce de 12 bytes de AES-GCM.
   - `masked_hint` (TEXT NULL): Últimos 4 caracteres no sensibles.
   - `base_url` (TEXT NULL): Endpoint para modelos locales o proxies propios.
   - `selected_model` (TEXT): Modelo activo por proveedor.
   - `updated_at` (TEXT ISO-8601)

### Flujo para evitar repetir demostraciones ya logradas
1. Al escribir o confirmar un objetivo en la **Sección 1**, el frontend consulta `GET /api/proofs/lookup?q=...`.
2. El backend busca coincidencias por `normalized_key` (y búsqueda por similitud léxica sobre `theorems` ya resueltos).
3. Si `is_solved == 1`, la UI muestra de inmediato un aviso:
   - **"Demostración ya lograda"** con fecha, axiomas usados y opción de **Cargar demostración validada** (solo lectura/estudio) o **Practicar nueva demostración** (ej. probar otra técnica sin borrar el logro anterior).

---

## 7. Contratos de la API Local (FastAPI)

- `GET /api/health` -> Estado del servidor y BD SQLite.
- `GET /api/providers` -> Lista de proveedores y su estado (sin secretos).
- `PUT /api/providers/{provider_id}` -> Guardar API key (se cifra al vuelo), modelo o `base_url` local.
- `DELETE /api/providers/{provider_id}/credentials` -> Borrar credencial cifrada.
- `POST /api/providers/{provider_id}/test` -> Prueba rápida de conectividad con el proveedor.
- `POST /api/auth/oauth/{provider_id}/start` -> Inicia flujo PKCE y devuelve `authorization_url`.
- `GET /api/auth/oauth/callback` -> Recibe `code`, canjea tokens y los guarda cifrados en `provider_configs`.
- `GET /api/theorems` -> Historial de objetivos (filtrable por `solved=true`).
- `GET /api/theorems/lookup?objective=...` -> Verifica si el objetivo ya fue demostrado o tiene contexto guardado.
- `POST /api/theorems/context` -> Crea/recupera el teorema y solicita a `hilbert_agent` el `ContextPack` (axiomas y definiciones).
- `POST /api/theorems/{id}/hints` -> Solicita el siguiente nivel de *hint* al agente y lo registra en `hints_history`.
- `POST /api/theorems/{id}/draft` -> Guarda un borrador intermedio (`status = 'draft'`) en SQLite sin consumir llamadas al LLM.
- `POST /api/theorems/{id}/evaluate` -> Envía el borrador Markdown+LaTeX a `hilbert_agent.evaluate_proof`, guarda el intento y, si resulta `validated`, marca `theorems.is_solved = 1`.

---

## 8. Plan de Desarrollo por Fases y Commits Atómicos

> **Regla de Gobernanza Git**: Ningún agente ni script ejecutará `git commit` ni `git push`. Al cerrar y verificar cada fase con pruebas, se presentará el resumen de cambios y el **mensaje de commit sugerido** para que el usuario lo revise y ejecute manualmente.

| Fase | Alcance | Verificación requerida antes del commit | Mensaje de commit sugerido |
| :--- | :--- | :--- | :--- |
| **Fase 0** | Especificación (`SPEC.md`), guía de colaboración (`CONTEXT.md`) y `.gitignore` actualizado para Python + Vue + SQLite + secretos. | Revisión y aprobación humana del Spec. | `docs: definir SPEC, CONTEXT y reglas base del repositorio` |
| **Fase 1** | Esqueleto `backend/`, SQLite (`migrations.sql` + repositorios con deduplicación de demostraciones logradas) y bóveda `AES-256-GCM` (`vault.py`). | `pytest` pasando pruebas de cifrado/descifrado, permisos `0600` y deduplicación en SQLite en memoria/temporal. | `feat(db): implementar persistencia SQLite y boveda AES-256-GCM` |
| **Fase 2** | Paquete aislado `hilbert_agent/`: contratos, cargador de prompts `.md` y adaptadores HTTP (`httpx`) para Gemini, Claude, OpenAI y modelos locales. | `pytest` con respuestas HTTP simuladas validando parseo de contexto, hints graduales, evaluación y aislamiento de imports. | `feat(agent): crear nucleo aislado del agente y adaptadores LLM` |
| **Fase 3** | API REST en FastAPI (`routers/providers.py`, `routers/proofs.py`) y flujo OAuth 2.0 PKCE loopback (`oauth.py`). | `pytest` con `TestClient` verificando que ningún endpoint filtre API keys/tokens y probando el ciclo completo con proveedor mock. | `feat(api): exponer endpoints FastAPI y soporte OAuth2 PKCE` |
| **Fase 4** | Frontend Vue 3 + Vite minimalista (`vue` + `katex`): layout en 3 secciones, renderizador Markdown+LaTeX seguro, chips de sugerencias matemáticas y modal de proveedores. | `npm run build` / chequeo de tipos limpio y prueba visual/funcional del renderizado LaTeX y las 3 secciones. | `feat(ui): construir interfaz Vue 3 en tres paneles con KaTeX` |
| **Fase 5** | Integración E2E: alerta/vista de demostraciones ya logradas, selector de historial local, scripts de arranque local y actualización de `README.md`. | Flujo completo extremo a extremo verificado (objetivo -> contexto -> hint -> evaluación -> detección de logro previo). | `feat(app): completar flujo E2E, cache de logros y guia de uso` |
