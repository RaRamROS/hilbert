"""Repositorios de dominio para teoremas, intentos, hints y credenciales cifradas."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from app.db.connection import DatabaseManager, utc_now_iso
from app.security.vault import CredentialVault, EncryptedPayload, mask_secret

VALID_PROVIDERS = frozenset({"google", "claude", "openai", "local"})
VALID_ATTEMPT_STATUSES = frozenset({"draft", "incomplete", "flawed", "validated"})

_LEADING_VERBS_RE = re.compile(
    r"^(?:por\s+favor\s+)?"
    r"(?:demostrar|demuestra|demuestre|probar|prueba|pruebe|mostrar|muestra|verificar|verifica)"
    r"(?:\s+que|\s+la|\s+el|\s+los|\s+las)?\s+",
    re.IGNORECASE,
)

_MATH_CANONICAL_SUBS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\\sqrt\s*\{\s*([^}]+)\s*\}"), r"sqrt(\1)"),
    (re.compile(r"\braiz\s+cuadrada\s+de\s+([a-z0-9]+)\b"), r"sqrt(\1)"),
    (re.compile(r"\braiz\s+de\s+([a-z0-9]+)\b"), r"sqrt(\1)"),
    (re.compile(r"\\mathbb\s*\{\s*r\s*\}"), "reales"),
    (re.compile(r"\b(?:los\s+)?(?:numeros\s+)?reales\b"), "reales"),
    (re.compile(r"\\mathbb\s*\{\s*z\s*\}"), "enteros"),
    (re.compile(r"\b(?:los\s+)?(?:numeros\s+)?enteros\b"), "enteros"),
    (re.compile(r"\\mathbb\s*\{\s*q\s*\}"), "racionales"),
    (re.compile(r"\b(?:los\s+)?(?:numeros\s+)?racionales\b"), "racionales"),
    (re.compile(r"\\mathbb\s*\{\s*n\s*\}"), "naturales"),
    (re.compile(r"\b(?:los\s+)?(?:numeros\s+)?naturales\b"), "naturales"),
    (re.compile(r"\bcero\b"), "0"),
)

_STOPWORDS = frozenset(
    {"de", "del", "la", "el", "los", "las", "en", "es", "un", "una", "que", "por", "para"}
)


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def normalize_objective(raw_objective: str) -> str:
    """Genera una clave canónica determinista para evitar repetir demostraciones logradas.

    Ejemplos que convergen a la misma clave:
    - "Demostrar que raíz de 2 es irracional"
    - "Demuestra que $\\sqrt{2}$ es irracional."
    - "Probar que sqrt(2) es irracional"
    """
    cleaned = _strip_accents(raw_objective.strip()).lower()
    cleaned = cleaned.replace("$", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,;:!?¿¡")
    cleaned = _LEADING_VERBS_RE.sub("", cleaned)

    for pattern, replacement in _MATH_CANONICAL_SUBS:
        cleaned = pattern.sub(replacement, cleaned)

    # Remueve artículos iniciales redundantes tras quitar el verbo ("la unicidad..." -> "unicidad...")
    cleaned = re.sub(r"^(?:la|el|los|las)\s+", "", cleaned)
    cleaned = re.sub(r"[^\w()+*/=<>^-]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _significant_tokens(normalized_key: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]+", normalized_key))
    filtered = tokens - _STOPWORDS
    return filtered if filtered else tokens


@dataclass(frozen=True)
class TheoremRecord:
    id: int
    raw_objective: str
    normalized_key: str
    domain: str
    context: dict[str, Any]
    is_solved: bool
    solved_at: str | None
    created_at: str


@dataclass(frozen=True)
class AttemptRecord:
    id: int
    theorem_id: int
    proof_markdown: str
    status: str
    evaluation: dict[str, Any]
    provider: str
    model: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class HintRecord:
    id: int
    theorem_id: int
    level: int
    hint_markdown: str
    created_at: str


@dataclass(frozen=True)
class LookupResult:
    """Resultado de búsqueda previa antes de iniciar una demostración."""

    normalized_key: str
    exact_match: TheoremRecord | None
    validated_attempt: AttemptRecord | None
    similar_solved: list[TheoremRecord]


@dataclass(frozen=True)
class ProviderPublicConfig:
    """Vista segura de configuración de proveedor apta para enviarse al frontend."""

    provider_id: str
    auth_mode: str
    is_configured: bool
    masked_hint: str | None
    base_url: str | None
    selected_model: str
    updated_at: str


def _row_to_theorem(row: Any) -> TheoremRecord:
    return TheoremRecord(
        id=int(row["id"]),
        raw_objective=str(row["raw_objective"]),
        normalized_key=str(row["normalized_key"]),
        domain=str(row["domain"]),
        context=json.loads(row["context_json"] or "{}"),
        is_solved=bool(row["is_solved"]),
        solved_at=row["solved_at"],
        created_at=str(row["created_at"]),
    )


def _row_to_attempt(row: Any) -> AttemptRecord:
    return AttemptRecord(
        id=int(row["id"]),
        theorem_id=int(row["theorem_id"]),
        proof_markdown=str(row["proof_markdown"]),
        status=str(row["status"]),
        evaluation=json.loads(row["evaluation_json"] or "{}"),
        provider=str(row["provider"]),
        model=str(row["model"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def _row_to_hint(row: Any) -> HintRecord:
    return HintRecord(
        id=int(row["id"]),
        theorem_id=int(row["theorem_id"]),
        level=int(row["level"]),
        hint_markdown=str(row["hint_markdown"]),
        created_at=str(row["created_at"]),
    )


def _row_to_public_provider(row: Any) -> ProviderPublicConfig:
    provider_id = str(row["provider_id"])
    auth_mode = str(row["auth_mode"])
    has_secret = row["encrypted_secret"] is not None and row["nonce"] is not None
    # Un proveedor local se considera configurado si tiene base_url válido; los remotos requieren secreto
    is_configured = bool(row["base_url"]) if provider_id == "local" else (
        auth_mode in {"api_key", "oauth"} and has_secret
    )
    return ProviderPublicConfig(
        provider_id=provider_id,
        auth_mode=auth_mode,
        is_configured=is_configured,
        masked_hint=row["masked_hint"],
        base_url=row["base_url"],
        selected_model=str(row["selected_model"]),
        updated_at=str(row["updated_at"]),
    )


class TheoremRepository:
    """Acceso a objetivos matemáticos, hints e historial de demostraciones logradas."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    def get_by_id(self, theorem_id: int) -> TheoremRecord | None:
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM theorems WHERE id = ?",
                (theorem_id,),
            ).fetchone()
        return _row_to_theorem(row) if row else None

    def lookup(self, raw_objective: str, *, similarity_threshold: float = 0.6) -> LookupResult:
        """Verifica si el objetivo ya existe o si hay demostraciones similares ya logradas."""
        norm_key = normalize_objective(raw_objective)
        if not norm_key:
            return LookupResult(
                normalized_key="",
                exact_match=None,
                validated_attempt=None,
                similar_solved=[],
            )

        with self._db.connect() as conn:
            exact_row = conn.execute(
                "SELECT * FROM theorems WHERE normalized_key = ?",
                (norm_key,),
            ).fetchone()
            exact_match = _row_to_theorem(exact_row) if exact_row else None

            validated_attempt: AttemptRecord | None = None
            if exact_match is not None:
                val_row = conn.execute(
                    """
                    SELECT * FROM proof_attempts
                    WHERE theorem_id = ? AND status = 'validated'
                    ORDER BY id DESC LIMIT 1
                    """,
                    (exact_match.id,),
                ).fetchone()
                if val_row:
                    validated_attempt = _row_to_attempt(val_row)

            solved_rows = conn.execute(
                "SELECT * FROM theorems WHERE is_solved = 1 ORDER BY solved_at DESC"
            ).fetchall()

        query_tokens = _significant_tokens(norm_key)
        similar_solved: list[TheoremRecord] = []
        for row in solved_rows:
            candidate = _row_to_theorem(row)
            if exact_match and candidate.id == exact_match.id:
                continue
            cand_tokens = _significant_tokens(candidate.normalized_key)
            union = query_tokens | cand_tokens
            if not union:
                continue
            jaccard = len(query_tokens & cand_tokens) / len(union)
            if jaccard >= similarity_threshold:
                similar_solved.append(candidate)

        return LookupResult(
            normalized_key=norm_key,
            exact_match=exact_match,
            validated_attempt=validated_attempt,
            similar_solved=similar_solved,
        )

    def get_or_create(
        self,
        raw_objective: str,
        *,
        domain: str = "",
        context: dict[str, Any] | None = None,
    ) -> TheoremRecord:
        norm_key = normalize_objective(raw_objective)
        if not norm_key:
            raise ValueError("El objetivo de demostración no puede estar vacío.")

        now = utc_now_iso()
        context_str = json.dumps(context or {}, ensure_ascii=False)
        with self._db.connect() as conn:
            existing = conn.execute(
                "SELECT * FROM theorems WHERE normalized_key = ?",
                (norm_key,),
            ).fetchone()
            if existing:
                return _row_to_theorem(existing)

            cursor = conn.execute(
                """
                INSERT INTO theorems (
                    raw_objective, normalized_key, domain, context_json, is_solved, created_at
                ) VALUES (?, ?, ?, ?, 0, ?)
                """,
                (raw_objective.strip(), norm_key, domain, context_str, now),
            )
            created = conn.execute(
                "SELECT * FROM theorems WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        assert created is not None
        return _row_to_theorem(created)

    def update_context(
        self,
        theorem_id: int,
        *,
        domain: str,
        context: dict[str, Any],
    ) -> TheoremRecord:
        context_str = json.dumps(context, ensure_ascii=False)
        with self._db.connect() as conn:
            conn.execute(
                "UPDATE theorems SET domain = ?, context_json = ? WHERE id = ?",
                (domain, context_str, theorem_id),
            )
            updated = conn.execute(
                "SELECT * FROM theorems WHERE id = ?",
                (theorem_id,),
            ).fetchone()
        if updated is None:
            raise KeyError(f"No existe el teorema con id={theorem_id}")
        return _row_to_theorem(updated)

    def list_theorems(self, *, only_solved: bool = False) -> list[TheoremRecord]:
        query = "SELECT * FROM theorems"
        if only_solved:
            query += " WHERE is_solved = 1"
        query += " ORDER BY id DESC"
        with self._db.connect() as conn:
            rows = conn.execute(query).fetchall()
        return [_row_to_theorem(r) for r in rows]

    def record_hint(self, theorem_id: int, *, level: int, hint_markdown: str) -> HintRecord:
        if level < 1:
            raise ValueError("El nivel de hint debe ser >= 1.")
        now = utc_now_iso()
        with self._db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO hints_history (theorem_id, level, hint_markdown, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (theorem_id, level, hint_markdown, now),
            )
            row = conn.execute(
                "SELECT * FROM hints_history WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        assert row is not None
        return _row_to_hint(row)

    def list_hints(self, theorem_id: int) -> list[HintRecord]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM hints_history WHERE theorem_id = ? ORDER BY level ASC, id ASC",
                (theorem_id,),
            ).fetchall()
        return [_row_to_hint(r) for r in rows]

    def record_attempt(
        self,
        theorem_id: int,
        *,
        proof_markdown: str,
        status: str,
        evaluation: dict[str, Any] | None = None,
        provider: str = "",
        model: str = "",
    ) -> AttemptRecord:
        if status not in VALID_ATTEMPT_STATUSES:
            raise ValueError(f"Estado de intento inválido: {status}")

        now = utc_now_iso()
        eval_str = json.dumps(evaluation or {}, ensure_ascii=False)
        with self._db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO proof_attempts (
                    theorem_id, proof_markdown, status, evaluation_json,
                    provider, model, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (theorem_id, proof_markdown, status, eval_str, provider, model, now, now),
            )
            if status == "validated":
                conn.execute(
                    """
                    UPDATE theorems
                    SET is_solved = 1, solved_at = COALESCE(solved_at, ?)
                    WHERE id = ?
                    """,
                    (now, theorem_id),
                )
            row = conn.execute(
                "SELECT * FROM proof_attempts WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        assert row is not None
        return _row_to_attempt(row)

    def get_validated_attempt(self, theorem_id: int) -> AttemptRecord | None:
        with self._db.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM proof_attempts
                WHERE theorem_id = ? AND status = 'validated'
                ORDER BY id DESC LIMIT 1
                """,
                (theorem_id,),
            ).fetchone()
        return _row_to_attempt(row) if row else None

    def list_attempts(self, theorem_id: int) -> list[AttemptRecord]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM proof_attempts WHERE theorem_id = ? ORDER BY id DESC",
                (theorem_id,),
            ).fetchall()
        return [_row_to_attempt(r) for r in rows]


class ProviderConfigRepository:
    """Persistencia de configuraciones de proveedores con cifrado AES-256-GCM integrado."""

    def __init__(self, db: DatabaseManager, vault: CredentialVault) -> None:
        self._db = db
        self._vault = vault

    def _validate_provider_id(self, provider_id: str) -> None:
        if provider_id not in VALID_PROVIDERS:
            raise ValueError(f"Proveedor no soportado: {provider_id}")

    def list_public_configs(self) -> list[ProviderPublicConfig]:
        with self._db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM provider_configs ORDER BY provider_id ASC"
            ).fetchall()
        return [_row_to_public_provider(r) for r in rows]

    def get_public_config(self, provider_id: str) -> ProviderPublicConfig:
        self._validate_provider_id(provider_id)
        with self._db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Configuración no inicializada para proveedor: {provider_id}")
        return _row_to_public_provider(row)

    def save_api_key(
        self,
        provider_id: str,
        *,
        api_key: str,
        selected_model: str | None = None,
        base_url: str | None = None,
    ) -> ProviderPublicConfig:
        self._validate_provider_id(provider_id)
        cleaned_key = api_key.strip()
        if not cleaned_key:
            raise ValueError("La API key no puede estar vacía.")

        encrypted = self._vault.encrypt_secret(cleaned_key, context_id=provider_id)
        hint = mask_secret(cleaned_key)
        now = utc_now_iso()

        with self._db.connect() as conn:
            current = conn.execute(
                "SELECT selected_model, base_url FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
            if current is None:
                raise KeyError(f"Proveedor no inicializado: {provider_id}")

            model_to_save = selected_model or str(current["selected_model"])
            url_to_save = base_url if base_url is not None else current["base_url"]

            conn.execute(
                """
                UPDATE provider_configs
                SET auth_mode = 'api_key',
                    encrypted_secret = ?,
                    nonce = ?,
                    masked_hint = ?,
                    base_url = ?,
                    selected_model = ?,
                    updated_at = ?
                WHERE provider_id = ?
                """,
                (
                    encrypted.ciphertext,
                    encrypted.nonce,
                    hint,
                    url_to_save,
                    model_to_save,
                    now,
                    provider_id,
                ),
            )
            updated = conn.execute(
                "SELECT * FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
        assert updated is not None
        return _row_to_public_provider(updated)

    def save_oauth_tokens(
        self,
        provider_id: str,
        *,
        token_bundle: dict[str, Any],
        account_hint: str = "OAuth activo",
        selected_model: str | None = None,
    ) -> ProviderPublicConfig:
        self._validate_provider_id(provider_id)
        if "access_token" not in token_bundle or not token_bundle["access_token"]:
            raise ValueError("El bundle OAuth debe contener un 'access_token' válido.")

        encrypted = self._vault.encrypt_json(token_bundle, context_id=provider_id)
        now = utc_now_iso()

        with self._db.connect() as conn:
            current = conn.execute(
                "SELECT selected_model FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
            if current is None:
                raise KeyError(f"Proveedor no inicializado: {provider_id}")

            model_to_save = selected_model or str(current["selected_model"])
            conn.execute(
                """
                UPDATE provider_configs
                SET auth_mode = 'oauth',
                    encrypted_secret = ?,
                    nonce = ?,
                    masked_hint = ?,
                    selected_model = ?,
                    updated_at = ?
                WHERE provider_id = ?
                """,
                (
                    encrypted.ciphertext,
                    encrypted.nonce,
                    account_hint,
                    model_to_save,
                    now,
                    provider_id,
                ),
            )
            updated = conn.execute(
                "SELECT * FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
        assert updated is not None
        return _row_to_public_provider(updated)

    def save_local_config(
        self,
        *,
        base_url: str,
        selected_model: str,
        api_key: str | None = None,
    ) -> ProviderPublicConfig:
        cleaned_url = base_url.strip()
        if not cleaned_url:
            raise ValueError("El endpoint base_url del modelo local no puede estar vacío.")

        if api_key and api_key.strip():
            return self.save_api_key(
                "local",
                api_key=api_key,
                selected_model=selected_model,
                base_url=cleaned_url,
            )

        now = utc_now_iso()
        with self._db.connect() as conn:
            conn.execute(
                """
                UPDATE provider_configs
                SET auth_mode = 'none',
                    encrypted_secret = NULL,
                    nonce = NULL,
                    masked_hint = NULL,
                    base_url = ?,
                    selected_model = ?,
                    updated_at = ?
                WHERE provider_id = 'local'
                """,
                (cleaned_url, selected_model.strip(), now),
            )
            updated = conn.execute(
                "SELECT * FROM provider_configs WHERE provider_id = 'local'"
            ).fetchone()
        assert updated is not None
        return _row_to_public_provider(updated)

    def clear_credentials(self, provider_id: str) -> ProviderPublicConfig:
        self._validate_provider_id(provider_id)
        now = utc_now_iso()
        with self._db.connect() as conn:
            conn.execute(
                """
                UPDATE provider_configs
                SET auth_mode = 'none',
                    encrypted_secret = NULL,
                    nonce = NULL,
                    masked_hint = NULL,
                    updated_at = ?
                WHERE provider_id = ?
                """,
                (now, provider_id),
            )
            updated = conn.execute(
                "SELECT * FROM provider_configs WHERE provider_id = ?",
                (provider_id,),
            ).fetchone()
        assert updated is not None
        return _row_to_public_provider(updated)

    def load_decrypted_api_key(self, provider_id: str) -> str | None:
        """Uso exclusivo interno del backend para invocar adaptadores LLM."""
        self._validate_provider_id(provider_id)
        with self._db.connect() as conn:
            row = conn.execute(
                """
                SELECT auth_mode, encrypted_secret, nonce
                FROM provider_configs WHERE provider_id = ?
                """,
                (provider_id,),
            ).fetchone()
        if not row or row["auth_mode"] != "api_key" or not row["encrypted_secret"]:
            return None
        payload = EncryptedPayload(
            ciphertext=bytes(row["encrypted_secret"]),
            nonce=bytes(row["nonce"]),
        )
        return self._vault.decrypt_secret(payload, context_id=provider_id)

    def load_decrypted_oauth_tokens(self, provider_id: str) -> dict[str, Any] | None:
        """Uso exclusivo interno del backend para invocar adaptadores con OAuth."""
        self._validate_provider_id(provider_id)
        with self._db.connect() as conn:
            row = conn.execute(
                """
                SELECT auth_mode, encrypted_secret, nonce
                FROM provider_configs WHERE provider_id = ?
                """,
                (provider_id,),
            ).fetchone()
        if not row or row["auth_mode"] != "oauth" or not row["encrypted_secret"]:
            return None
        payload = EncryptedPayload(
            ciphertext=bytes(row["encrypted_secret"]),
            nonce=bytes(row["nonce"]),
        )
        return self._vault.decrypt_json(payload, context_id=provider_id)
