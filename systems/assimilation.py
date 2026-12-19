"""Processo de Assimilação (Cap. 4, pág. 122-124): Teste de Assimilação, sorteio de
cartas, aquisição/remoção de mutações e ativações com custo.

Fluxo oficial (resumo):
 1. Ao perder um Nível de Determinação (D-1, E+1) faz-se o Teste de Assimilação:
    1 d10 + 1 d12 por Nível E atingido (o novo nível incluso). TODOS os dados contam.
 2. Cada A = uma carta Evolutiva, cada B = Adaptativa, cada C = Inoportuna; no próximo
    momento calmo/repouso as cartas são sorteadas e as mutações escolhidas gastando os
    símbolos (todos os pontos precisam ser gastos).
 3. Se as C acumuladas em Inoportunas + as C do teste atingirem 10, o(a) Infectado(a)
    perde o controle da personagem.
DÚVIDAS: ver docs/ESPECIFICACAO.md (custo de mutações Adaptativas/Singulares com
símbolos mistos é tratado como gasto do mesmo tipo de símbolo do pool).
"""
from __future__ import annotations

import random

from .characters import Character
from .conversion import Symbols
from .dice import DicePool, Die, roll_pool
from .mutations import LIMITE_C, get_card, get_mutation, sortear_cartas
from .resources import Change, RuleError, gastar_d, gastar_e


def pilha_teste_assimilacao(E: int) -> DicePool:
    if E < 1:
        raise RuleError("O Teste de Assimilação exige Nível de Assimilação ≥ 1.")
    return DicePool({10: 1, 12: E})


def rolar_teste_assimilacao(ch: Character, rng: random.Random | None = None) -> list[Die]:
    if not ch.teste_pendente:
        raise RuleError("Não há Teste de Assimilação pendente para este personagem.")
    return roll_pool(pilha_teste_assimilacao(ch.E), rng)


def aplicar_teste_assimilacao(ch: Character, dados: list[Die]) -> dict:
    """Registra o resultado do teste (todos os dados mantidos) e checa o limite de C."""
    if not ch.teste_pendente:
        raise RuleError("Não há Teste de Assimilação pendente.")
    total = Symbols()
    for d in dados:
        total = total + d.symbols
    c_antes = ch.c_acumuladas
    ch.pool_assimilacao = total.as_dict()
    ch.teste_pendente = False
    perdeu = c_antes + total.C >= LIMITE_C
    if perdeu:
        ch.perdido_para_assimilacao = True
    return {"simbolos": total, "c_acumuladas_antes": c_antes, "perdeu_controle": perdeu}


def sortear_para_personagem(ch: Character, rng: random.Random | None = None) -> list[str]:
    """Sorteia as cartas do teste (sem repetir cartas já sorteadas/possuídas)."""
    if ch.teste_pendente:
        raise RuleError("Role o Teste de Assimilação antes de sortear as cartas.")
    if not any(ch.pool_assimilacao.values()):
        raise RuleError("Não há símbolos a gastar.")
    if ch.cartas_sorteadas:
        raise RuleError("As cartas deste teste já foram sorteadas.")
    cartas = sortear_cartas(ch.pool_assimilacao, rng, set(_cartas_possuidas(ch)))
    ch.cartas_sorteadas = cartas
    return cartas


def _cartas_possuidas(ch: Character) -> list[str]:
    ids = []
    for mid in ch.mutacoes:
        m = get_mutation(mid)
        if m:
            ids.append(m["card_id"])
    return ids


def adquirir_mutacao(ch: Character, mut_id: str, *, forcar: bool = False) -> list[Change]:
    """Compra uma mutação gastando símbolos do pool. `forcar` = ato do Assimilador
    (concede sem custo/sorteio; necessário para Assimilações Singulares, cuja
    obtenção depende do Assimilador/bioma)."""
    m = get_mutation(mut_id)
    if not m:
        raise RuleError("Mutação inexistente no catálogo.")
    if mut_id in ch.mutacoes:
        raise RuleError("O personagem já possui essa mutação.")
    antes = {"pool": dict(ch.pool_assimilacao), "mutações": len(ch.mutacoes)}
    if forcar:
        ch.mutacoes.append(mut_id)
        return [Change("Mutações", antes["mutações"], len(ch.mutacoes), f"concedida: {m['nome']}")]
    if m["categoria"] == "singular":
        raise RuleError("Assimilações Singulares são concedidas pelo Assimilador.")
    if m["card_id"] not in ch.cartas_sorteadas:
        raise RuleError("Essa carta não foi sorteada no seu Teste de Assimilação.")
    if m["min_E"] and ch.E < m["min_E"]:
        raise RuleError(f"Requer Nível de Assimilação E ≥ {m['min_E']} (você tem E {ch.E}).")
    pool = dict(ch.pool_assimilacao)
    for simb, qtd in m["custo"].items():
        if pool.get(simb, 0) < qtd:
            raise RuleError(f"Símbolos insuficientes: custo {qtd}{simb}, disponível {pool.get(simb, 0)}{simb}.")
    # Evolutiva/Adaptativa: mutações do mesmo card devem seguir em ordem? (o livro não impõe)
    for simb, qtd in m["custo"].items():
        pool[simb] -= qtd
    ch.pool_assimilacao = {k: v for k, v in pool.items() if v}
    ch.mutacoes.append(mut_id)
    return [Change("Pool de símbolos", _fmt(antes["pool"]), _fmt(ch.pool_assimilacao) or "—", f"comprou {m['nome']}"),
            Change("Mutações", antes["mutações"], len(ch.mutacoes))]


def remover_mutacao(ch: Character, mut_id: str) -> list[Change]:
    if mut_id not in ch.mutacoes:
        raise RuleError("O personagem não possui essa mutação.")
    ch.mutacoes.remove(mut_id)
    return [Change("Mutações", len(ch.mutacoes) + 1, len(ch.mutacoes), f"removida {mut_id}")]


def _fmt(p: dict) -> str:
    return " ".join(f"{p[s]}{s}" for s in "ABC" if p.get(s))


def ativar_mutacao(ch: Character, mut_id: str) -> list[Change]:
    """Paga o custo EXPLÍCITO de ativação (d/e) de uma mutação. Só mutações com
    `custo_ativacao` no catálogo podem ser ativadas; o efeito narrativo é do Assimilador."""
    if mut_id not in ch.mutacoes:
        raise RuleError("O personagem não possui essa mutação.")
    m = get_mutation(mut_id)
    custo = m.get("custo_ativacao")
    if not custo:
        raise RuleError("Essa mutação não tem custo de ativação explícito (efeito passivo ou narrativo).")
    changes: list[Change] = []
    # valida tudo antes de cobrar
    from copy import deepcopy
    t = deepcopy(ch)
    plano = []
    for k in ("e", "d"):
        v = custo.get(k)
        if v is None:
            continue
        if v == "all" or v == "todos":
            if k != "e" or t.e < 1:
                raise RuleError("É preciso ter ao menos 1 e para essa ativação.")
            v = t.e
        plano.append((k, int(v)))
    for k, v in plano:
        (gastar_e if k == "e" else gastar_d)(t, v)
    for k, v in plano:
        changes += (gastar_e if k == "e" else gastar_d)(ch, v)
    return changes


def card_info(card_id: str) -> dict | None:
    return get_card(card_id)
