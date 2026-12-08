#!/usr/bin/env bash
# Compila la UI Vue 3 y sirve toda la aplicación Hilbert localmente en http://127.0.0.1:8000
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UVICORN_BIN="${ROOT_DIR}/backend/hilbert-backend/bin/uvicorn"
PORT="${HILBERT_PORT:-8000}"

if [ ! -x "${UVICORN_BIN}" ]; then
    echo "Error: No existe el entorno aislado 'hilbert-backend'. Ejecuta primero: ./scripts/setup.sh" >&2
    exit 1
fi

echo "==> Compilando interfaz Vue 3 + KaTeX..."
npm --prefix "${ROOT_DIR}/frontend" run build

echo "==> Hilbert disponible en: http://127.0.0.1:${PORT}"
cd "${ROOT_DIR}/backend"
HILBERT_SERVE_STATIC=1 exec "${UVICORN_BIN}" app.main:app --host 127.0.0.1 --port "${PORT}"
