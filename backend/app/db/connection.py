"""Gestión de conexiones SQLite nativas con modo WAL e integridad referencial."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

MIGRATIONS_PATH = Path(__file__).with_name("migrations.sql")

DEFAULT_PROVIDERS: tuple[tuple[str, str, str | None], ...] = (
    ("google", "gemini-2.5-flash", None),
    ("claude", "claude-sonnet-4-20250514", None),
    ("openai", "gpt-4.1-mini", None),
    ("local", "qwen2.5:7b", "http://127.0.0.1:11434/v1"),
)


def utc_now_iso() -> str:
    """Timestamp UTC en formato ISO-8601."""
    return datetime.now(UTC).isoformat()


class DatabaseManager:
    """Administra conexiones y migraciones sobre un archivo SQLite local."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    @property
    def db_path(self) -> Path:
        return self._db_path

    def _prepare_directory(self) -> None:
        if str(self._db_path) == ":memory:":
            return
        parent = self._db_path.parent
        parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(parent, 0o700)
        except OSError:
            pass

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Abre una conexión transaccional con `sqlite3.Row` y claves foráneas activas."""
        self._prepare_directory()
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        if str(self._db_path) != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Aplica el esquema declarativo y asegura las filas base de proveedores."""
        sql_script = MIGRATIONS_PATH.read_text(encoding="utf-8")
        now = utc_now_iso()
        with self.connect() as conn:
            conn.executescript(sql_script)
            for provider_id, default_model, default_url in DEFAULT_PROVIDERS:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO provider_configs (
                        provider_id, auth_mode, base_url, selected_model, updated_at
                    ) VALUES (?, 'none', ?, ?, ?)
                    """,
                    (provider_id, default_url, default_model, now),
                )
