"""Pruebas unitarias para SQLite, deduplicación de teoremas y credenciales cifradas."""

from __future__ import annotations

from pathlib import Path

from app.db.connection import DatabaseManager
from app.db.repositories import (
    ProviderConfigRepository,
    TheoremRepository,
    normalize_objective,
)
from app.security.vault import CredentialVault


def test_normalize_objective_converges_equivalent_formulations() -> None:
    k1 = normalize_objective("Demostrar que raíz de 2 es irracional")
    k2 = normalize_objective("Demuestra que $\\sqrt{2}$ es irracional.")
    k3 = normalize_objective("Probar que sqrt(2) es irracional")
    assert k1 == k2 == k3 == "sqrt(2) es irracional"

    u1 = normalize_objective("Demostrar la unicidad del cero en los reales")
    u2 = normalize_objective("Probar unicidad del $0$ en $\\mathbb{R}$")
    assert u1 == u2 == "unicidad del 0 en reales"


def test_theorem_deduplication_and_solved_detection(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "hilbert_test.db")
    db.init_db()
    repo = TheoremRepository(db)

    created = repo.get_or_create(
        "Demostrar que raíz de 2 es irracional",
        domain="Teoría de Números",
        context={"axioms": ["Definición de número racional p/q con mcd(p,q)=1"]},
    )
    assert not created.is_solved

    # Si se consulta con notación LaTeX equivalente, recupera el mismo registro sin duplicar
    same = repo.get_or_create("Demuestra que $\\sqrt{2}$ es irracional.")
    assert same.id == created.id

    # Registrar hints e intentos previos incompletos no marca el teorema como resuelto
    repo.record_hint(created.id, level=1, hint_markdown="Prueba por reducción al absurdo.")
    repo.record_attempt(
        created.id,
        proof_markdown="Supongamos que $\\sqrt{2} = p/q$...",
        status="incomplete",
        evaluation={"summary": "Falta concluir la contradicción con mcd(p, q) = 1."},
        provider="google",
        model="gemini-2.5-flash",
    )
    assert not repo.get_by_id(created.id).is_solved  # type: ignore[union-attr]

    # Al lograr una demostración validada, el teorema queda marcado como resuelto
    repo.record_attempt(
        created.id,
        proof_markdown="Demostración completa por contradicción con $p, q$ coprimos...",
        status="validated",
        evaluation={"summary": "Demostración rigurosa y completa."},
        provider="google",
        model="gemini-2.5-flash",
    )

    lookup = repo.lookup("Probar que sqrt(2) es irracional")
    assert lookup.exact_match is not None
    assert lookup.exact_match.is_solved is True
    assert lookup.exact_match.solved_at is not None
    assert lookup.validated_attempt is not None
    assert lookup.validated_attempt.status == "validated"
    assert len(repo.list_hints(created.id)) == 1


def test_similar_solved_theorem_detection(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "hilbert_sim.db")
    db.init_db()
    repo = TheoremRepository(db)

    t = repo.get_or_create("Demostrar la unicidad del 0 neutro aditivo en los reales")
    repo.record_attempt(
        t.id,
        proof_markdown="Sean $0$ y $0'$ neutros aditivos...",
        status="validated",
    )

    # Una redacción cercana pero no idéntica aparece en `similar_solved`
    lookup = repo.lookup("Unicidad del elemento neutro aditivo 0 en los reales")
    assert lookup.exact_match is None
    assert len(lookup.similar_solved) == 1
    assert lookup.similar_solved[0].id == t.id


def test_provider_credentials_encrypted_at_rest_and_never_exposed(tmp_path: Path) -> None:
    db_path = tmp_path / "hilbert_providers.db"
    db = DatabaseManager(db_path)
    db.init_db()
    vault = CredentialVault(tmp_path / "master.key")
    providers = ProviderConfigRepository(db, vault)

    initial = providers.list_public_configs()
    assert {p.provider_id for p in initial} == {"google", "claude", "openai", "local"}

    raw_api_key = "sk-ant-api03-ULTRA-SECRET-KEY-9876"
    public_claude = providers.save_api_key(
        "claude",
        api_key=raw_api_key,
        selected_model="claude-sonnet-4-20250514",
    )
    assert public_claude.is_configured is True
    assert public_claude.auth_mode == "api_key"
    assert public_claude.masked_hint == "****9876"
    assert raw_api_key not in str(public_claude)

    # Verificar directamente sobre el binario SQLite que la clave en texto plano NO existe en disco
    with db.connect() as conn:
        row = conn.execute(
            "SELECT encrypted_secret FROM provider_configs WHERE provider_id = 'claude'"
        ).fetchone()
    assert row is not None
    assert raw_api_key.encode("utf-8") not in bytes(row["encrypted_secret"])
    assert raw_api_key.encode("utf-8") not in db_path.read_bytes()

    # Solo el método interno de backend puede recuperar el secreto descifrado
    assert providers.load_decrypted_api_key("claude") == raw_api_key

    # Guardar tokens OAuth para Google y verificar aislamiento
    oauth_bundle = {"access_token": "ya29.secret_oauth", "refresh_token": "1//refresh_secret"}
    public_google = providers.save_oauth_tokens(
        "google",
        token_bundle=oauth_bundle,
        account_hint="estudiante@gmail.com",
    )
    assert public_google.is_configured is True
    assert public_google.auth_mode == "oauth"
    assert public_google.masked_hint == "estudiante@gmail.com"
    assert providers.load_decrypted_oauth_tokens("google") == oauth_bundle

    # Limpiar credenciales revoca acceso inmediatamente
    cleared = providers.clear_credentials("claude")
    assert cleared.is_configured is False
    assert cleared.masked_hint is None
    assert providers.load_decrypted_api_key("claude") is None
