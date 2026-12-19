"""Esquema do banco (SQLite). Versionado em `database/migrations/`.

Tabelas:
  characters  — fichas (uma por jogador por servidor); `data` = Character em JSON
  rolls       — histórico de rolagens
  audit_log   — histórico de alterações relevantes da ficha
  settings    — configuração por servidor (cargo de Assimilador)
  conflicts   — Conflitos ativos (ferramenta do Assimilador)
"""
SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS characters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    owner_id INTEGER NOT NULL,
    nome TEXT NOT NULL,
    data TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (guild_id, owner_id)
);
CREATE TABLE IF NOT EXISTS rolls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    channel_id INTEGER,
    user_id INTEGER NOT NULL,
    character_id INTEGER,
    character_nome TEXT,
    aptidoes TEXT,
    descricao TEXT,
    dados TEXT NOT NULL,
    mantidos TEXT NOT NULL,
    resultado TEXT NOT NULL,
    administrativa INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_rolls_guild ON rolls (guild_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_rolls_char ON rolls (character_id, id DESC);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    character_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    evento TEXT NOT NULL,
    detalhe TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_audit_char ON audit_log (character_id, id DESC);
CREATE TABLE IF NOT EXISTS settings (
    guild_id INTEGER PRIMARY KEY,
    assimilador_role_id INTEGER
);
CREATE TABLE IF NOT EXISTS conflicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    nome TEXT NOT NULL,
    data TEXT NOT NULL,
    ativo INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
