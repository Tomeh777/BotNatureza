"""Geração de dados e interpretação da notação.

A geração aleatória (roll_pool) é separada da interpretação (conversion.py),
permitindo testes determinísticos via `rng` injetável.

NOTAÇÃO (do material do projeto; ícones do livro: 6 = d6, 1 = d10, 2 = d12):
    "36 21 22"  -> 3 d6, 2 d10, 2 d12
Também aceita texto livre: "3d6 2d10 2d12", "3d6+2d10".
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field

from .conversion import DIE_SIDES, Symbols, convert_face, face_symbols

# ícone -> lados  (glossário do livro, pág. 140)
ICON_TO_SIDES = {"6": 6, "1": 10, "2": 12}

MAX_DICE = 25  # limite técnico do menu de seleção do Discord (ADAPTAÇÃO TÉCNICA)


@dataclass
class Die:
    index: int           # posição na pilha (1..n), usada para seleção
    sides: int
    face: int
    origin: str = ""     # rótulo opcional ("Percepção", "Furtividade"...)

    @property
    def symbols(self) -> Symbols:
        return convert_face(self.sides, self.face)

    @property
    def text(self) -> str:
        return face_symbols(self.sides, self.face)


@dataclass
class DicePool:
    spec: dict[int, int] = field(default_factory=dict)   # lados -> quantidade

    def total(self) -> int:
        return sum(self.spec.values())

    def __str__(self) -> str:
        return " ".join(f"{n}d{s}" for s, n in sorted(self.spec.items()) if n)


def parse_notation(text: str) -> DicePool:
    """Interpreta a notação de dados. Levanta ValueError se inválida."""
    raw = text.strip().lower()
    if not raw:
        raise ValueError("Notação vazia.")
    spec: dict[int, int] = {}
    # Formato "NdL"
    if re.search(r"d\s*\d", raw):
        parts = re.findall(r"(\d+)\s*d\s*(\d+)", raw)
        rest = re.sub(r"(\d+)\s*d\s*(\d+)", "", raw)
        if not parts or re.sub(r"[\s+,;]", "", rest):
            raise ValueError(f"Notação inválida: {text!r}")
        for n, s in parts:
            _add(spec, int(s), int(n))
    else:
        # Formato dos ícones: "<qtd><ícone>" separados por espaço: "36 21 22"
        tokens = re.split(r"[\s+,;]+", raw)
        for tok in tokens:
            if not re.fullmatch(r"\d+", tok) or len(tok) < 2:
                raise ValueError(f"Notação inválida: {text!r}")
            qty, icon = int(tok[:-1]), tok[-1]
            if icon not in ICON_TO_SIDES:
                raise ValueError(f"Ícone de dado desconhecido '{icon}' em {tok!r} "
                                 "(use 6=d6, 1=d10, 2=d12).")
            _add(spec, ICON_TO_SIDES[icon], qty)
    pool = DicePool(spec)
    if pool.total() == 0:
        raise ValueError("A pilha precisa ter pelo menos 1 dado.")
    if pool.total() > MAX_DICE:
        raise ValueError(f"Máximo de {MAX_DICE} dados por rolagem.")
    return pool


def _add(spec: dict[int, int], sides: int, qty: int) -> None:
    if sides not in DIE_SIDES:
        raise ValueError(f"Dado d{sides} não existe em Assimilação RPG (use d6, d10, d12).")
    if qty < 0:
        raise ValueError("Quantidade negativa.")
    spec[sides] = spec.get(sides, 0) + qty


def roll_pool(pool: DicePool, rng: random.Random | None = None,
              labels: dict[int, str] | None = None) -> list[Die]:
    """Rola todos os dados da pilha. Ordem: d6, d10, d12."""
    rng = rng or random.SystemRandom()
    dice: list[Die] = []
    i = 1
    for sides in sorted(pool.spec):
        for _ in range(pool.spec[sides]):
            dice.append(Die(i, sides, rng.randint(1, sides), (labels or {}).get(sides, "")))
            i += 1
    return dice


def dice_from_faces(faces: list[tuple[int, int]]) -> list[Die]:
    """Cria dados a partir de faces conhecidas (testes determinísticos)."""
    return [Die(i, s, f) for i, (s, f) in enumerate(faces, 1)]
