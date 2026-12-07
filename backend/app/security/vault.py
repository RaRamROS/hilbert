"""Bóveda local AES-256-GCM para credenciales de proveedores y tokens OAuth.

Diseño de seguridad:
- La clave maestra de 256 bits reside fuera del repositorio (`~/.config/hilbert/master.key`)
  y se crea de forma atómica con permisos POSIX `0600`.
- Cada secreto se cifra con AES-256-GCM usando un nonce aleatorio único de 96 bits (12 bytes).
- Se vincula el `context_id` (ej. `provider_id`) como Associated Authenticated Data (AAD)
  para impedir ataques de intercambio de filas cifradas en SQLite.
"""

from __future__ import annotations

import json
import os
import secrets
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

KEY_BYTES = 32
NONCE_BYTES = 12


class VaultError(Exception):
    """Error al acceder o validar integridad de la bóveda criptográfica."""


@dataclass(frozen=True)
class EncryptedPayload:
    """Representación serializable para almacenamiento en SQLite."""

    ciphertext: bytes
    nonce: bytes


def mask_secret(secret: str) -> str:
    """Genera una vista previa no sensible sin exponer claves cortas."""
    cleaned = secret.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "****"
    return f"****{cleaned[-4:]}"


class CredentialVault:
    """Cifrador autenticado AES-256-GCM respaldado por clave maestra local."""

    def __init__(self, master_key_path: Path, passphrase: str | None = None) -> None:
        self._master_key_path = master_key_path
        self._passphrase = passphrase
        self._raw_key: bytes | None = None

    def _ensure_master_key(self) -> bytes:
        if self._raw_key is not None:
            return self._raw_key

        parent = self._master_key_path.parent
        parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(parent, 0o700)
        except OSError:
            pass

        if not self._master_key_path.exists():
            generated = secrets.token_bytes(KEY_BYTES)
            flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
            fd = os.open(self._master_key_path, flags, 0o600)
            try:
                os.write(fd, generated)
            finally:
                os.close(fd)

        st_mode = stat.S_IMODE(self._master_key_path.stat().st_mode)
        if st_mode & 0o077:
            os.chmod(self._master_key_path, 0o600)

        file_bytes = self._master_key_path.read_bytes()
        if len(file_bytes) != KEY_BYTES:
            raise VaultError(
                f"Clave maestra inválida en {self._master_key_path}: "
                f"se esperaban {KEY_BYTES} bytes."
            )

        if self._passphrase:
            kdf = Scrypt(
                salt=file_bytes,
                length=KEY_BYTES,
                n=2**14,
                r=8,
                p=1,
            )
            self._raw_key = kdf.derive(self._passphrase.encode("utf-8"))
        else:
            self._raw_key = file_bytes

        return self._raw_key

    def encrypt_secret(self, plaintext: str, *, context_id: str) -> EncryptedPayload:
        """Cifra un secreto en texto plano vinculándolo a `context_id` vía AAD."""
        if not plaintext:
            raise ValueError("El secreto a cifrar no puede estar vacío.")
        key = self._ensure_master_key()
        nonce = secrets.token_bytes(NONCE_BYTES)
        aad = context_id.encode("utf-8")
        ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), aad)
        return EncryptedPayload(ciphertext=ciphertext, nonce=nonce)

    def decrypt_secret(
        self,
        payload: EncryptedPayload,
        *,
        context_id: str,
    ) -> str:
        """Descifra y verifica autenticidad GCM del secreto para `context_id`."""
        if len(payload.nonce) != NONCE_BYTES:
            raise VaultError("Tamaño de nonce AES-GCM inválido.")
        key = self._ensure_master_key()
        aad = context_id.encode("utf-8")
        try:
            raw = AESGCM(key).decrypt(payload.nonce, payload.ciphertext, aad)
        except InvalidTag as exc:
            raise VaultError(
                "Fallo de autenticación AES-GCM: datos corruptos, contexto distinto o clave incorrecta."
            ) from exc
        return raw.decode("utf-8")

    def encrypt_json(
        self,
        data: dict[str, Any],
        *,
        context_id: str,
    ) -> EncryptedPayload:
        """Cifra un diccionario (ej. bundle de tokens OAuth) como JSON canónico."""
        serialized = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        return self.encrypt_secret(serialized, context_id=context_id)

    def decrypt_json(
        self,
        payload: EncryptedPayload,
        *,
        context_id: str,
    ) -> dict[str, Any]:
        """Descifra un diccionario previamente protegido con `encrypt_json`."""
        decoded = self.decrypt_secret(payload, context_id=context_id)
        parsed = json.loads(decoded)
        if not isinstance(parsed, dict):
            raise VaultError("El contenido JSON descifrado no es un objeto válido.")
        return parsed
