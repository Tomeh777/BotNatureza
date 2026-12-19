import random

import pytest

from systems import assimilation as asm
from systems.characters import novo_personagem
from systems.conversion import Symbols
from systems.dice import dice_from_faces
from systems.mutations import LIMITE_C, catalogo, get_mutation, sortear_cartas
from systems.resources import RuleError


def test_catalogo_integro():
    cat = catalogo()
    assert {c["categoria"] for c in cat["cartas"]} == {"evolutiva", "adaptativa", "inoportuna", "singular"}
    ids = [m["id"] for c in cat["cartas"] for m in c["mutacoes"]]
    assert len(ids) == len(set(ids)) == 273
    for c in cat["cartas"]:
        assert c["mutacoes"], c["id"]
        for m in c["mutacoes"]:
            assert m["texto"].strip() and sum(m["custo"].values()) >= 1, m["id"]
            assert set(m["custo"]) <= {"A", "B", "C"}


def test_custos_por_categoria():
    for m in (m for c in catalogo()["cartas"] if c["categoria"] == "evolutiva" for m in c["mutacoes"]):
        assert set(m["custo"]) == {"A"}
    for m in (m for c in catalogo()["cartas"] if c["categoria"] == "inoportuna" for m in c["mutacoes"]):
        assert set(m["custo"]) == {"C"}


def test_teste_de_assimilacao_1d10_mais_1d12_por_E():
    for E in (1, 2, 5):
        assert asm.pilha_teste_assimilacao(E).spec == {10: 1, 12: E}
    with pytest.raises(RuleError):
        asm.pilha_teste_assimilacao(0)


def test_fluxo_completo_teste_sorteio_compra():
    ch = novo_personagem(1, 1, "X")
    dados = asm.rolar_teste_assimilacao(ch, random.Random(5))
    assert len(dados) == 2 and ch.teste_pendente
    # resultado determinístico: d10 face 9 = ABC ; d12 face 7 = AA  -> 3A 1B 1C
    r = asm.aplicar_teste_assimilacao(ch, dice_from_faces([(10, 9), (12, 7)]))
    assert r["simbolos"] == Symbols(3, 1, 1) and not r["perdeu_controle"]
    assert ch.pool_assimilacao == {"A": 3, "B": 1, "C": 1} and not ch.teste_pendente
    cartas = asm.sortear_para_personagem(ch, random.Random(1))
    assert len(cartas) == 5
    assert sum(1 for c in cartas if c.startswith("EV")) == 3
    assert sum(1 for c in cartas if c.startswith("AD")) == 1
    assert sum(1 for c in cartas if c.startswith("IN")) == 1
    with pytest.raises(RuleError):
        asm.sortear_para_personagem(ch)


def test_compra_valida_custo_carta_e_nivel():
    ch = novo_personagem(1, 1, "X")
    ch.pool_assimilacao = {"A": 2}
    ch.cartas_sorteadas = ["EV-2"]
    asm.adquirir_mutacao(ch, "EV-2-1")                 # custo 1A
    assert ch.pool_assimilacao == {"A": 1} and ch.aptidao("Reação") == ch.aptidoes["Reação"] + 1
    with pytest.raises(RuleError):
        asm.adquirir_mutacao(ch, "EV-2-1")             # já possui
    with pytest.raises(RuleError):
        asm.adquirir_mutacao(ch, "EV-2-3")             # custo 3A, só há 1A
    ch.pool_assimilacao = {"A": 9}
    with pytest.raises(RuleError):
        asm.adquirir_mutacao(ch, "EV-2-4")             # exige E 3+
    with pytest.raises(RuleError):
        asm.adquirir_mutacao(ch, "EV-3-1")             # carta não sorteada
    with pytest.raises(RuleError):
        asm.adquirir_mutacao(ch, "SG-A-1")             # Singular: só Assimilador


def test_assimilador_pode_conceder_e_remover():
    ch = novo_personagem(1, 1, "X")
    asm.adquirir_mutacao(ch, "SG-A-1", forcar=True)
    assert "SG-A-1" in ch.mutacoes
    asm.remover_mutacao(ch, "SG-A-1")
    with pytest.raises(RuleError):
        asm.remover_mutacao(ch, "SG-A-1")


def test_limite_de_10_c_perde_controle():
    ch = novo_personagem(1, 1, "X")
    ch.mutacoes = ["IN-A-6"]                           # custo 6C
    assert ch.c_acumuladas == 6
    ch.teste_pendente = True
    r = asm.aplicar_teste_assimilacao(ch, dice_from_faces([(12, 12), (12, 12)]))   # 4 C
    assert r["perdeu_controle"] and ch.c_acumuladas + 4 >= LIMITE_C and ch.perdido_para_assimilacao


def test_c_neutralizadas_reduzem_acumulo():
    ch = novo_personagem(1, 1, "X")
    ch.mutacoes = ["IN-A-3"]
    ch.c_neutralizadas = 1
    assert ch.c_acumuladas == 2


def test_sorteio_sem_reposicao_e_respeita_quantidade():
    cartas = sortear_cartas({"A": 13, "B": 13, "C": 13}, random.Random(0))
    assert len(cartas) == len(set(cartas)) == 39
    cartas2 = sortear_cartas({"A": 99}, random.Random(0))
    assert len(cartas2) == 13               # baralho só tem 13 cartas


def test_ativacao_com_custo_explicito():
    ch = novo_personagem(1, 1, "X")
    ch.mutacoes = ["EV-A-1"]                          # Sensibilidade: gasta 1 d
    r = asm.ativar_mutacao(ch, "EV-A-1")
    assert ch.d == 8 and r[0].antes == 9
    ch.d, ch.suscetivel = 0, True
    with pytest.raises(RuleError):
        asm.ativar_mutacao(ch, "EV-A-1")
    ch.mutacoes = ["EV-2-1"]
    with pytest.raises(RuleError):
        asm.ativar_mutacao(ch, "EV-2-1")              # sem custo explícito
    with pytest.raises(RuleError):
        asm.ativar_mutacao(ch, "EV-3-1")              # não possui


def test_ativacao_todos_os_e():
    ch = novo_personagem(1, 1, "X", D=6)
    ch.mutacoes = ["EV-9-6"]                          # Gênese: gasta todos os e
    asm.ativar_mutacao(ch, "EV-9-6")
    assert ch.e == 0
    with pytest.raises(RuleError):
        asm.ativar_mutacao(ch, "EV-9-6")


def test_efeitos_automaticos_do_catalogo_sao_os_esperados():
    from systems.mutations import parse_effects
    for apt_, base in {"Reação": 1, "Percepção": 1, "Resolução": 1, "Influência": 1, "Potência": 1, "Sagacidade": 1}.items():
        kinds = {e.kind for c in catalogo()["cartas"] for m in c["mutacoes"]
                 if m["card_id"] if False} if False else None
    efs = [e for c in catalogo()["cartas"] if c["categoria"] == "evolutiva" for m in c["mutacoes"] for e in parse_effects(m)]
    por_apt = {}
    for e in efs:
        por_apt.setdefault(e.aptitude, set()).add(e.kind)
    for a in ("Reação", "Percepção", "Resolução", "Influência", "Potência", "Sagacidade"):
        assert {"stat", "add_a_e", "cancel_c", "b_to_a", "add_a", "d6_to_d10"} <= por_apt[a], a
