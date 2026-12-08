#!/usr/bin/env bash
# Aprovisiona tanto el entorno Python aislado 'hilbert-backend' como el frontend Vue 3.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> [1/2] Verificando requisitos del sistema..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "Error: Python 3.12+ es requerido." >&2
    exit 1
fi

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    echo "Error: Node.js 22+ y npm son requeridos para el frontend Vue 3." >&2
    exit 1
fi

NODE_MAJOR="$(node -p "process.versions.node.split('.')[0]")"
if [ "${NODE_MAJOR}" -lt 20 ]; then
    echo "Error: Se recomienda Node.js 22+ (detectado Node ${NODE_MAJOR})." >&2
    exit 1
fi

echo "==> [2/2] Preparando entorno aislado Python 'hilbert-backend' y dependencias Vue 3..."
"${ROOT_DIR}/backend/scripts/setup_env.sh"

echo "==> Instalando dependencias mínimas del frontend (vue + katex)..."
npm --prefix "${ROOT_DIR}/frontend" install

echo ""
echo "✅ Instalación completa."
echo "   - Modo desarrollo (Vite + FastAPI con recarga en vivo): ./scripts/dev.sh"
echo "   - Modo aplicación local en un solo puerto (8000):       ./scripts/start.sh"
