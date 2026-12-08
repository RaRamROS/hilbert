#!/usr/bin/env bash
# Levanta en paralelo el backend FastAPI (127.0.0.1:8000) y el frontend Vue 3 + Vite (127.0.0.1:5173).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UVICORN_BIN="${ROOT_DIR}/backend/hilbert-backend/bin/uvicorn"

if [ ! -x "${UVICORN_BIN}" ]; then
    echo "Error: No existe el entorno aislado 'hilbert-backend'. Ejecuta primero: ./scripts/setup.sh" >&2
    exit 1
fi

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
    echo ""
    echo "==> Deteniendo servicios locales de Hilbert..."
    [ -n "${FRONTEND_PID}" ] && kill "${FRONTEND_PID}" 2>/dev/null || true
    [ -n "${BACKEND_PID}" ] && kill "${BACKEND_PID}" 2>/dev/null || true
    wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "==> Iniciando API local FastAPI en http://127.0.0.1:8000 ..."
(
    cd "${ROOT_DIR}/backend"
    exec "${UVICORN_BIN}" app.main:app --host 127.0.0.1 --port 8000 --reload
) &
BACKEND_PID=$!

echo "==> Iniciando interfaz Vue 3 en http://127.0.0.1:5173 ..."
npm --prefix "${ROOT_DIR}/frontend" run dev &
FRONTEND_PID=$!

wait -n "${BACKEND_PID}" "${FRONTEND_PID}"
