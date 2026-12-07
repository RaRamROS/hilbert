"""Pruebas unitarias para la bóveda criptográfica AES-256-GCM."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from app.security.vault import CredentialVault, EncryptedPayload, VaultError, mask_secret


def test_master_key_created_with_0600_permissions(tmp_path: Path) -> None:
    key_path = tmp_path / "secret_dir" / "master.key"
    vault = CredentialVault(key_path)

    payload = vault.encrypt_secret("sk-ant-super-secret-1234", context_id="claude")
    assert key_path.exists()

    mode = stat.S_IMODE(key_path.stat().st_mode)
    assert mode == 0o600
    assert vault.decrypt_secret(payload, context_id="claude") == "sk-ant-super-secret-1234"


def test_permissive_master_key_is_tightened_to_0600(tmp_path: Path) -> None:
    key_path = tmp_path / "master.key"
    key_path.write_bytes(os.urandom(32))
    os.chmod(key_path, 0o644)

    vault = CredentialVault(key_path)
    vault.encrypt_secret("AIzaSyTestKey9876", context_id="google")

    mode = stat.S_IMODE(key_path.stat().st_mode)
    assert mode == 0o600


def test_unique_nonce_and_aad_context_binding(tmp_path: Path) -> None:
    vault = CredentialVault(tmp_path / "master.key")

    p1 = vault.encrypt_secret("sk-proj-identical-secret", context_id="openai")
    p2 = vault.encrypt_secret("sk-proj-identical-secret", context_id="openai")
    assert p1.nonce != p2.nonce
    assert p1.ciphertext != p2.ciphertext

    # Un ciphertext generado para 'openai' no puede descifrarse bajo el contexto 'google'
    with pytest.raises(VaultError):
        vault.decrypt_secret(p1, context_id="google")


def test_tampered_ciphertext_raises_vault_error(tmp_path: Path) -> None:
    vault = CredentialVault(tmp_path / "master.key")
    payload = vault.encrypt_secret("secret-token-value", context_id="google")

    tampered_bytes = bytearray(payload.ciphertext)
    tampered_bytes[0] ^= 0xFF
    tampered = EncryptedPayload(ciphertext=bytes(tampered_bytes), nonce=payload.nonce)

    with pytest.raises(VaultError):
        vault.decrypt_secret(tampered, context_id="google")


def test_oauth_json_bundle_and_passphrase_derivation(tmp_path: Path) -> None:
    key_path = tmp_path / "master.key"
    vault_a = CredentialVault(key_path, passphrase="frase-local-estudiante")
    bundle = {
        "access_token": "ya29.a0AfH6SM...",
        "refresh_token": "1//0gxyz...",
        "expires_at": 1890000000,
    }

    encrypted = vault_a.encrypt_json(bundle, context_id="google")

    vault_same = CredentialVault(key_path, passphrase="frase-local-estudiante")
    assert vault_same.decrypt_json(encrypted, context_id="google") == bundle

    vault_wrong = CredentialVault(key_path, passphrase="otra-frase-incorrecta")
    with pytest.raises(VaultError):
        vault_wrong.decrypt_json(encrypted, context_id="google")


def test_mask_secret_never_exposes_short_keys() -> None:
    assert mask_secret("") == ""
    assert mask_secret("abc12345") == "****"
    assert mask_secret("sk-proj-1234567890abcd") == "****abcd"
