-- Esquema declarativo de Hilbert (SQLite 3)

CREATE TABLE IF NOT EXISTS theorems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    raw_objective TEXT NOT NULL,
    normalized_key TEXT NOT NULL UNIQUE,
    domain TEXT NOT NULL DEFAULT '',
    context_json TEXT NOT NULL DEFAULT '{}',
    is_solved INTEGER NOT NULL DEFAULT 0 CHECK (is_solved IN (0, 1)),
    solved_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_theorems_is_solved
    ON theorems (is_solved);

CREATE TABLE IF NOT EXISTS proof_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    theorem_id INTEGER NOT NULL,
    proof_markdown TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'incomplete', 'flawed', 'validated')),
    evaluation_json TEXT NOT NULL DEFAULT '{}',
    provider TEXT NOT NULL DEFAULT '',
    model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (theorem_id) REFERENCES theorems (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_proof_attempts_theorem_status
    ON proof_attempts (theorem_id, status);

CREATE TABLE IF NOT EXISTS hints_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    theorem_id INTEGER NOT NULL,
    level INTEGER NOT NULL CHECK (level >= 1),
    hint_markdown TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (theorem_id) REFERENCES theorems (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_hints_theorem
    ON hints_history (theorem_id, level);

CREATE TABLE IF NOT EXISTS provider_configs (
    provider_id TEXT PRIMARY KEY CHECK (provider_id IN ('google', 'claude', 'openai', 'local')),
    auth_mode TEXT NOT NULL DEFAULT 'none' CHECK (auth_mode IN ('api_key', 'oauth', 'none')),
    encrypted_secret BLOB,
    nonce BLOB,
    masked_hint TEXT,
    base_url TEXT,
    selected_model TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
