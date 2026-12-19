"""Catálogo de Características de Infectados (Cap. 2, pág. 83-89)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "caracteristicas.json"


@lru_cache(maxsize=1)
def catalogo() -> dict[str, dict]:
    return {c["nome"]: c for c in json.loads(DATA.read_text(encoding="utf-8"))["caracteristicas"]}
