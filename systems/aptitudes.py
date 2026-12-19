"""Aptidões (REGRA OFICIAL — Livro, pág. 44-56 e glossário pág. 140).

Instintos (d6): valor de 1 a 5. Conhecimentos e Práticas (d10): de 0 a 5.
Limites na criação (pág. 80-81 / resumo pág. 91):
  - Instintos: 1 em cada (6) + 3 livres = 9 pontos, no máximo 3 em cada.
  - Conhecimentos + Práticas: 7 pontos, no máximo 2 em cada.
"""
from __future__ import annotations

INSTINTOS = ["Influência", "Percepção", "Potência", "Reação", "Resolução", "Sagacidade"]
CONHECIMENTOS = ["Biologia", "Erudição", "Engenharia", "Geografia", "Medicina", "Segurança"]
PRATICAS = ["Armas", "Atletismo", "Expressão", "Furtividade", "Manufaturas", "Sobrevivência"]

CATEGORIA = {**{n: "instinto" for n in INSTINTOS},
             **{n: "conhecimento" for n in CONHECIMENTOS},
             **{n: "pratica" for n in PRATICAS}}
TODAS = INSTINTOS + CONHECIMENTOS + PRATICAS

MAX_INSTINTO, MIN_INSTINTO = 5, 1
MAX_APT, MIN_APT = 5, 0

# Criação
CRIACAO_INSTINTOS_TOTAL = 9
CRIACAO_INSTINTO_MAX = 3
CRIACAO_CP_TOTAL = 7
CRIACAO_CP_MAX = 2
CRIACAO_CARACTERISTICAS_PONTOS = 7   # "Pontos de Experiência" iniciais (pág. 83)


def normalizar(nome: str) -> str | None:
    """Aceita sem acento/caixa: 'percepcao' -> 'Percepção'."""
    import unicodedata

    def f(s: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", s.lower())
                       if unicodedata.category(c) != "Mn")
    alvo = f(nome.strip())
    for n in TODAS:
        if f(n) == alvo:
            return n
    return None


def aptidoes_padrao() -> dict[str, int]:
    """Valores iniciais antes da distribuição: Instintos 1, demais 0."""
    return {**{n: 1 for n in INSTINTOS},
            **{n: 0 for n in CONHECIMENTOS + PRATICAS}}


def validar_valor(nome: str, valor: int) -> None:
    if nome not in CATEGORIA:
        raise ValueError(f"Aptidão desconhecida: {nome}")
    if CATEGORIA[nome] == "instinto":
        if not MIN_INSTINTO <= valor <= MAX_INSTINTO:
            raise ValueError(f"Instinto deve ficar entre {MIN_INSTINTO} e {MAX_INSTINTO} (pág. 44).")
    elif not MIN_APT <= valor <= MAX_APT:
        raise ValueError(f"{nome} deve ficar entre {MIN_APT} e {MAX_APT} (pág. 44).")


def validar_criacao(apt: dict[str, int]) -> list[str]:
    """Retorna lista de problemas (vazia = ok) segundo as regras de criação.

    DÚVIDA registrada: o passo 8 do resumo permite converter os 7 pontos de
    'experiência' em Conhecimentos/Práticas a custo 2x o nível; isso é
    verificado em characters.validar_criacao_completa (aqui só o básico).
    """
    erros: list[str] = []
    for n in INSTINTOS:
        v = apt.get(n, 0)
        if v < 1:
            erros.append(f"{n}: mínimo 1 na criação.")
        if v > CRIACAO_INSTINTO_MAX:
            erros.append(f"{n}: máximo {CRIACAO_INSTINTO_MAX} na criação (pág. 80).")
    tot_i = sum(apt.get(n, 0) for n in INSTINTOS)
    if tot_i != CRIACAO_INSTINTOS_TOTAL:
        erros.append(f"Instintos somam {tot_i}; devem somar {CRIACAO_INSTINTOS_TOTAL} (6 iniciais + 3 livres).")
    return erros
