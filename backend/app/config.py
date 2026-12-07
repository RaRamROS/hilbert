"""Configuración de rutas y parámetros locales de Hilbert."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _default_config_dir() -> Path:
    xdg_config = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg_config) if xdg_config else Path.home() / ".config"
    return base / "hilbert"


def _default_data_dir() -> Path:
    xdg_data = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data) if xdg_data else Path.home() / ".local" / "share"
    return base / "hilbert"


@dataclass(frozen=True)
class AppSettings:
    """Rutas locales desacopladas del árbol git para evitar filtración de secretos o datos."""

    master_key_path: Path
    database_path: Path
    allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    )

    @classmethod
    def from_env(cls) -> AppSettings:
        master_key_env = os.environ.get("HILBERT_MASTER_KEY_PATH")
        db_path_env = os.environ.get("HILBERT_DB_PATH")

        master_key_path = (
            Path(master_key_env)
            if master_key_env
            else _default_config_dir() / "master.key"
        )
        database_path = (
            Path(db_path_env)
            if db_path_env
            else _default_data_dir() / "hilbert.db"
        )
        return cls(
            master_key_path=master_key_path,
            database_path=database_path,
        )
