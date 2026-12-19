"""Configuração via variáveis de ambiente (.env). O token NUNCA fica no código."""
from __future__ import annotations

import os
from pathlib import Path

try:                                   # python-dotenv é opcional
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:                    # pragma: no cover
    pass

TOKEN = os.getenv("DISCORD_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", str(Path(__file__).parent / "assimilacao.db"))
# Opcional: sincroniza os comandos instantaneamente em um servidor de testes.
DEV_GUILD_ID = int(os.getenv("DEV_GUILD_ID", "0") or 0) or None
ROLL_TIMEOUT_SECONDS = int(os.getenv("ROLL_TIMEOUT_SECONDS", "900"))
