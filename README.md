# Hilbert

Agente de IA local para instruir a estudiantes en la redacción rigurosa de demostraciones matemáticas (con soporte para Markdown + LaTeX, contexto axiomático, pistas progresivas y evaluación paso a paso).

Consulta la arquitectura completa y las fases de desarrollo en [`SPEC.md`](./SPEC.md) y las reglas para colaboradores en [`CONTEXT.md`](./CONTEXT.md).

---

## Requisitos de Instalación (Entorno Local)

Antes de preparar el proyecto, asegúrate de contar con las siguientes herramientas en el sistema:

- **Python**: `3.13+` (mínimo `3.12+`) junto con el módulo `venv` del sistema para crear el entorno aislado `hilbert-backend`.
  - En Debian / Ubuntu:
    ```bash
    sudo apt update && sudo apt install -y python3 python3-venv python3.13-venv
    ```
- **Node.js**: `22.x LTS` o superior (incluye `npm`, requerido para el frontend en Vue 3 + Vite).

---

## Preparación del Backend (`hilbert-backend`)

El backend utiliza un entorno virtual aislado llamado `hilbert-backend` para no interferir con los paquetes locales del sistema:

```bash
./backend/scripts/setup_env.sh
```

Para ejecutar la suite de pruebas del backend dentro del entorno aislado:

```bash
./backend/hilbert-backend/bin/pytest backend/tests
```
