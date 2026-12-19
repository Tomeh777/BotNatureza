"""Catálogo de Assimilações (cards/mutações) e motor de efeitos.

Fonte: Capítulo 4 do livro (pág. 122-162). O catálogo (data/assimilacoes.json)
foi transcrito das páginas do PDF por leitura visual; o texto das mutações é o
texto oficial. Mutações NÃO são criadas ou alteradas aqui.

MOTOR DE EFEITOS (ADAPTAÇÃO TÉCNICA): apenas os textos que seguem *modelos
fixos e inequívocos* são aplicados automaticamente (ver EFFECT_PATTERNS). Todo
o resto é mostrado ao jogador/Assimilador como lembrete na rolagem — o bot
NÃO transforma descrições narrativas em mecânica sem fundamento.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .aptitudes import TODAS

DATA = Path(__file__).resolve().parent.parent / "data" / "assimilacoes.json"
CATEGORIAS = ("evolutiva", "adaptativa", "inoportuna", "singular")
# Qual símbolo do Teste de Assimilação sorteia de qual baralho (pág. 124).
SIMBOLO_BARALHO = {"A": "evolutiva", "B": "adaptativa", "C": "inoportuna"}
LIMITE_C = 10   # pág. 124: 10 C acumuladas => perde o controle da personagem


@lru_cache(maxsize=1)
def _load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def catalogo() -> dict:
    return _load()


@lru_cache(maxsize=1)
def _indices() -> tuple[dict, dict]:
    cards, muts = {}, {}
    for c in _load()["cartas"]:
        cards[c["id"]] = c
        for m in c["mutacoes"]:
            muts[m["id"]] = {**m, "card_id": c["id"], "categoria": c["categoria"], "card": c["nome"]}
    return cards, muts


def get_card(card_id: str) -> dict | None:
    return _indices()[0].get(card_id)


def get_mutation(mut_id: str) -> dict | None:
    return _indices()[1].get(mut_id)


def cards_da_categoria(cat: str) -> list[dict]:
    return [c for c in _load()["cartas"] if c["categoria"] == cat]


def buscar(termo: str) -> list[dict]:
    """Busca por nome de card ou mutação (sem acento/caixa)."""
    import unicodedata

    def f(s: str) -> str:
        return "".join(ch for ch in unicodedata.normalize("NFD", s.lower())
                       if unicodedata.category(ch) != "Mn")
    t = f(termo)
    res = []
    for m in _indices()[1].values():
        if t in f(m["nome"]) or t in f(m["card"]):
            res.append(m)
    return res


def custo_texto(custo: dict[str, int]) -> str:
    return "".join(s * custo.get(s, 0) for s in "ABC")


def sortear_cartas(pool: dict[str, int], rng: random.Random | None = None,
                   excluir: set[str] | None = None) -> list[str]:
    """Pág. 124: para cada A uma carta Evolutiva, cada B uma Adaptativa,
    cada C uma Inoportuna. Sorteio sem reposição (é um baralho)."""
    rng = rng or random.SystemRandom()
    excluir = set(excluir or ())
    saiu: list[str] = []
    for simb, cat in SIMBOLO_BARALHO.items():
        disponiveis = [c["id"] for c in cards_da_categoria(cat) if c["id"] not in excluir]
        n = pool.get(simb, 0)
        rng.shuffle(disponiveis)
        escolhidas = disponiveis[:n]
        saiu += escolhidas
        excluir |= set(escolhidas)
    return saiu


# --------------------------------------------------------------------------
# Efeitos automáticos
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Effect:
    kind: str            # stat | keep_extra | cancel_c | b_to_a | add_a | add_a_e | d6_to_d10
                         # | ignore_s4 | s_bonus | regen_double | regen_s2
    aptitude: str | None
    source: str          # nome da mutação
    e_cost: int = 0
    amount: int = 1


_APT = r"([A-Za-zÀ-ú]+)"
EFFECT_PATTERNS: list[tuple[str, re.Pattern, dict]] = [
    ("stat", re.compile(rf"^Recebe um ponto em {_APT} – pode ultrapassar o limite máximo"), {}),
    ("keep_extra", re.compile(rf"[Mm]antenha um dado adicional sempre que o\(a\) Infectado\(a\) realizar um teste que inclua {_APT}\.?$"), {}),
    ("keep_extra", re.compile(rf"^Sempre que realizar um teste que inclua {_APT}, mantenha um dado adicional\.?$"), {}),
    ("cancel_c", re.compile(rf"teste que inclua {_APT}, anule C no resultado"), {}),
    ("b_to_a", re.compile(rf"teste que inclua {_APT}, (?:você pode )?substitua qualquer (?:quantidade|número) de B (?:por A no resultado|no resultado por A)"), {}),
    ("b_to_a", re.compile(rf"teste que inclua {_APT}, você pode substituir qualquer número de B no resultado por A"), {}),
    ("add_a_e", re.compile(rf"teste que inclua {_APT}, você pode usar um e para adicionar A ao resultado"), {"e_cost": 1}),
    ("add_a", re.compile(rf"teste que inclua {_APT}, você adiciona (?:um )?A ao resultado"), {}),
    ("add_a", re.compile(rf"teste que inclua {_APT}, adicione A ao resultado"), {}),
    ("d6_to_d10", re.compile(rf"teste que inclua {_APT}, substitua todos os d6 por d10 na pilha de dados"), {}),
    ("ignore_s4", re.compile(r"^Ignora a penalidade do S 4"), {}),
    ("s_bonus", re.compile(r"^Recebe um s adicional em cada S"), {}),
    ("regen_double", re.compile(r"^Ao concluir uma Recuperação, dobre os s Regenerados"), {}),
    ("regen_s2", re.compile(r"^Pode se Regenerar sem ajuda médica mesmo quando reduzido ao S 2"), {}),
]


def parse_effects(mut: dict) -> list[Effect]:
    texto = " ".join(mut["texto"].split())
    out: list[Effect] = []
    for kind, rx, extra in EFFECT_PATTERNS:
        m = rx.search(texto)
        if not m:
            continue
        apt = m.group(1) if m.groups() else None
        if apt is not None and apt not in TODAS:
            continue
        # evita dupla contagem do mesmo tipo/aptidão por padrões alternativos
        if any(e.kind == kind and e.aptitude == apt for e in out):
            continue
        out.append(Effect(kind, apt, mut["nome"], extra.get("e_cost", 0)))
    return out


def efeitos_do_personagem(mut_ids: list[str]) -> list[Effect]:
    efs: list[Effect] = []
    for mid in mut_ids:
        m = get_mutation(mid)
        if m:
            efs += parse_effects(m)
    return efs


def efeitos_manuais(mut_ids: list[str], aptidoes_do_teste: list[str]) -> list[dict]:
    """Mutações do personagem que citam uma das aptidões do teste mas NÃO foram
    aplicadas automaticamente — exibidas como lembrete (aplicação manual)."""
    lembretes = []
    for mid in mut_ids:
        m = get_mutation(mid)
        if not m or parse_effects(m):
            continue
        if any(a in m["texto"] for a in aptidoes_do_teste):
            lembretes.append(m)
    return lembretes


# --------------------------------------------------------------------------
# Texto para exibição
# --------------------------------------------------------------------------
EMOJI = {"A": "🪲", "B": "🦌", "C": "🐺"}


def icones(texto: str, emoji: dict[str, str] | None = None) -> str:
    """Troca os marcadores [A] [B] [C] por emojis e simplifica [d6]... (exibição)."""
    em = emoji or EMOJI
    t = texto
    for s in "ABC":
        t = t.replace(f"[{s}]", em[s])
    t = re.sub(r"\[(d6|d10|d12|d|e|s|E|S|P|D)\]", lambda m: f"**{m.group(1)}**", t)
    return t
