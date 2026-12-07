#!/usr/bin/env bash
# Crea y aprovisiona el entorno virtual aislado 'hilbert-backend' sin tocar paquetes del sistema.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
ENV_NAME="hilbert-backend"
ENV_PATH="${BACKEND_DIR}/${ENV_NAME}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "==> Preparando entorno aislado '${ENV_NAME}' en: ${ENV_PATH}"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
    echo "Error: No se encontró '${PYTHON_BIN}'. Instala Python 3.12+ antes de continuar." >&2
    exit 1
fi

if [ ! -x "${ENV_PATH}/bin/python" ]; then
    if ! "${PYTHON_BIN}" -m venv "${ENV_PATH}"; then
        echo "" >&2
        echo "Error: Falló la creación del entorno virtual '${ENV_NAME}' (falta ensurepip)." >&2
        echo "En Debian/Ubuntu instala el paquete venv correspondiente a tu versión de Python:" >&2
        echo "  sudo apt update && sudo apt install -y python3-venv python3.13-venv" >&2
        rm -rf "${ENV_PATH}"
        exit 1
    fi
    echo "==> Entorno '${ENV_NAME}' creado correctamente."
else
    echo "==> El entorno '${ENV_NAME}' ya existe. Reutilizando entorno aislado."
fi

echo "==> Actualizando pip e instalando dependencias dentro de '${ENV_NAME}'..."
"${ENV_PATH}/bin/python" -m pip install --upgrade pip
"${ENV_PATH}/bin/pip" install -e "${BACKEND_DIR}[dev]"

echo ""
echo "==> Listo. Para activar el entorno manualmente:"
echo "    source backend/${ENV_NAME}/bin/activate"
echo "==> Para correr los tests:"
echo "    backend/${ENV_NAME}/bin/pytest backend/tests"
