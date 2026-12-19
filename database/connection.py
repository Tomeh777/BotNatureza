"""Acesso ao SQLite + repositório. Sem dependências além da biblioteca padrão."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from systems.characters import Character

from .models import SCHEMA, SCHEMA_VERSION

MIGRATIONS = Path(__file__).parent / "migrations"


class Database:
    def __init__(self, path: str | Path = "assimilacao.db"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL" if self.path != ":memory:" else "PRAGMA journal_mode = MEMORY")
        self.migrate()

    def migrate(self) -> None:
        self.conn.executescript(SCHEMA)
        row = self.conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        atual = int(row["value"]) if row else 0
        if atual < 1:
            atual = 1
        for f in sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql")):
            n = int(f.name[:3])
            if n > atual:
                self.conn.executescript(f.read_text(encoding="utf-8"))
                atual = n
        self.conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('schema_version', ?)",
                          (str(max(atual, SCHEMA_VERSION)),))
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------ personagens
    def salvar_personagem(self, ch: Character) -> Character:
        data = ch.to_json()
        if ch.id is None:
            try:
                cur = self.conn.execute(
                    "INSERT INTO characters (guild_id, owner_id, nome, data) VALUES (?,?,?,?)",
                    (ch.guild_id, ch.owner_id, ch.nome, data))
            except sqlite3.IntegrityError as e:
                raise ValueError("Este jogador já possui um personagem neste servidor.") from e
            ch.id = cur.lastrowid
        else:
            self.conn.execute(
                "UPDATE characters SET nome=?, data=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (ch.nome, data, ch.id))
        self.conn.commit()
        return ch

    def _ch(self, row) -> Character | None:
        if not row:
            return None
        ch = Character.from_json(row["data"])
        ch.id = row["id"]
        return ch

    def personagem_do_jogador(self, guild_id: int, owner_id: int) -> Character | None:
        return self._ch(self.conn.execute(
            "SELECT * FROM characters WHERE guild_id=? AND owner_id=?", (guild_id, owner_id)).fetchone())

    def personagem_por_id(self, char_id: int) -> Character | None:
        return self._ch(self.conn.execute("SELECT * FROM characters WHERE id=?", (char_id,)).fetchone())

    def listar_personagens(self, guild_id: int) -> list[Character]:
        rows = self.conn.execute("SELECT * FROM characters WHERE guild_id=? ORDER BY nome", (guild_id,)).fetchall()
        return [self._ch(r) for r in rows]

    def excluir_personagem(self, char_id: int) -> None:
        self.conn.execute("DELETE FROM characters WHERE id=?", (char_id,))
        self.conn.commit()

    # ------------------------------------------------------------- histórico
    def registrar_rolagem(self, *, guild_id, channel_id, user_id, ch: Character | None, aptidoes: list[str],
                          descricao: str, dados: list[dict], mantidos: list[int], resultado: dict,
                          administrativa: bool = False) -> int:
        cur = self.conn.execute(
            "INSERT INTO rolls (guild_id, channel_id, user_id, character_id, character_nome, aptidoes, descricao,"
            " dados, mantidos, resultado, administrativa) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (guild_id, channel_id, user_id, ch.id if ch else None, ch.nome if ch else None,
             ", ".join(aptidoes), descricao, json.dumps(dados, ensure_ascii=False),
             json.dumps(mantidos), json.dumps(resultado, ensure_ascii=False), int(administrativa)))
        self.conn.commit()
        return cur.lastrowid

    def historico_rolagens(self, guild_id: int, *, user_id: int | None = None,
                           character_id: int | None = None, limite: int = 10,
                           incluir_administrativas: bool = False) -> list[dict]:
        q = "SELECT * FROM rolls WHERE guild_id=?"
        args: list = [guild_id]
        if user_id is not None:
            q += " AND user_id=?"; args.append(user_id)
        if character_id is not None:
            q += " AND character_id=?"; args.append(character_id)
        if not incluir_administrativas:
            q += " AND administrativa=0"
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limite)
        return [dict(r) for r in self.conn.execute(q, args).fetchall()]

    def rolagem(self, roll_id: int, guild_id: int) -> dict | None:
        r = self.conn.execute("SELECT * FROM rolls WHERE id=? AND guild_id=?", (roll_id, guild_id)).fetchone()
        return dict(r) if r else None

    def log(self, guild_id: int, character_id: int, actor_id: int, evento: str, detalhe: str = "") -> None:
        self.conn.execute("INSERT INTO audit_log (guild_id, character_id, actor_id, evento, detalhe) VALUES (?,?,?,?,?)",
                          (guild_id, character_id, actor_id, evento, detalhe))
        self.conn.commit()

    def historico_ficha(self, character_id: int, limite: int = 15) -> list[dict]:
        return [dict(r) for r in self.conn.execute(
            "SELECT * FROM audit_log WHERE character_id=? ORDER BY id DESC LIMIT ?", (character_id, limite))]

    # ------------------------------------------------------------ configuração
    def definir_cargo_assimilador(self, guild_id: int, role_id: int | None) -> None:
        self.conn.execute("INSERT INTO settings (guild_id, assimilador_role_id) VALUES (?,?) "
                          "ON CONFLICT(guild_id) DO UPDATE SET assimilador_role_id=excluded.assimilador_role_id",
                          (guild_id, role_id))
        self.conn.commit()

    def cargo_assimilador(self, guild_id: int) -> int | None:
        r = self.conn.execute("SELECT assimilador_role_id FROM settings WHERE guild_id=?", (guild_id,)).fetchone()
        return r["assimilador_role_id"] if r else None

    # ---------------------------------------------------------------- conflitos
    def conflito_ativo(self, guild_id: int, channel_id: int) -> tuple[int, dict] | None:
        r = self.conn.execute("SELECT id, data FROM conflicts WHERE guild_id=? AND channel_id=? AND ativo=1 "
                              "ORDER BY id DESC LIMIT 1", (guild_id, channel_id)).fetchone()
        return (r["id"], json.loads(r["data"])) if r else None

    def criar_conflito(self, guild_id: int, channel_id: int, nome: str, data: dict) -> int:
        cur = self.conn.execute("INSERT INTO conflicts (guild_id, channel_id, nome, data) VALUES (?,?,?,?)",
                                (guild_id, channel_id, nome, json.dumps(data, ensure_ascii=False)))
        self.conn.commit()
        return cur.lastrowid

    def salvar_conflito(self, conflict_id: int, data: dict, ativo: bool = True) -> None:
        self.conn.execute("UPDATE conflicts SET data=?, ativo=? WHERE id=?",
                          (json.dumps(data, ensure_ascii=False), int(ativo), conflict_id))
        self.conn.commit()
