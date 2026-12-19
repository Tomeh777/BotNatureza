"""Conversão de faces numéricas em símbolos (REGRA OFICIAL — Livro, pág. 43,
"Como jogar com dados numéricos").

Única fonte de verdade da tabela. Nenhum outro módulo duplica essa lógica.

Símbolos:  A = Sucesso, B = Adaptação, C = Pressão.
Os resultados são SÍMBOLOS (contagens), nunca números comuns.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Iterable

D6, D10, D12 = 6, 10, 12
DIE_SIDES = (D6, D10, D12)

# Tabela oficial. Cada entrada é a string de símbolos da face ("" = face vazia "—").
_TABLE: dict[int, dict[int, str]] = {
    D6: {1: "", 2: "", 3: "C", 4: "C", 5: "BC", 6: "A"},
    D10: {1: "", 2: "", 3: "C", 4: "C", 5: "BC", 6: "A",
          7: "AA", 8: "AB", 9: "ABC", 10: "AAC"},
    D12: {1: "", 2: "", 3: "C", 4: "C", 5: "BC", 6: "A",
          7: "AA", 8: "AB", 9: "ABC", 10: "AAC", 11: "ABBC", 12: "CC"},
}

SYMBOLS = ("A", "B", "C")


@dataclass(frozen=True)
class Symbols:
    """Contagem imutável de símbolos A/B/C."""
    A: int = 0
    B: int = 0
    C: int = 0

    def __add__(self, other: "Symbols") -> "Symbols":
        return Symbols(self.A + other.A, self.B + other.B, self.C + other.C)

    def as_dict(self) -> dict[str, int]:
        return {"A": self.A, "B": self.B, "C": self.C}

    def total(self) -> int:
        return self.A + self.B + self.C

    def __str__(self) -> str:  # ex.: "AAB C" -> "AAB·C"
        return symbols_to_text(self)


def face_symbols(sides: int, face: int) -> str:
    """Símbolos de uma face (string, '' se vazia). Valida dado e face."""
    if sides not in _TABLE:
        raise ValueError(f"Dado inválido: d{sides}. Use d6, d10 ou d12.")
    if face not in _TABLE[sides]:
        raise ValueError(f"Face {face} não existe em d{sides}.")
    return _TABLE[sides][face]


def convert_face(sides: int, face: int) -> Symbols:
    s = face_symbols(sides, face)
    return Symbols(s.count("A"), s.count("B"), s.count("C"))


def convert_many(faces: Iterable[tuple[int, int]]) -> Symbols:
    """Soma os símbolos de várias (lados, face)."""
    total = Symbols()
    for sides, face in faces:
        total = total + convert_face(sides, face)
    return total


def symbols_to_text(sym: Symbols, empty: str = "—") -> str:
    out = "A" * sym.A + "B" * sym.B + "C" * sym.C
    return out if out else empty


def count_from_text(text: str) -> Symbols:
    c = Counter(text)
    return Symbols(c.get("A", 0), c.get("B", 0), c.get("C", 0))


def full_table() -> dict[int, dict[int, str]]:
    """Cópia da tabela (para testes e para /regras)."""
    return {k: dict(v) for k, v in _TABLE.items()}
