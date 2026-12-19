import random

import pytest

from systems.characters import novo_personagem
from systems.dice import dice_from_faces
from systems.resources import RuleError
from systems.rolls import RollRequest, RollSession, cobrar_custos, iniciar_rolagem, planejar_pilha


def ficha(**apt):
    ch = novo_personagem(1, 1, "Teste")
    ch.aptidoes.update({"Percepção": 2, "Reação": 3, "Resolução": 2, "Potência": 2, "Furtividade": 2, "Medicina": 0})
    ch.aptidoes.update(apt)
    return ch


def sessao(ch, req, faces):
    plan = planejar_pilha(ch, req)
    return RollSession(ch, req, plan, dice_from_faces(faces))


def test_pilha_basica_instinto_mais_pratica():
    ch = ficha()
    p = planejar_pilha(ch, RollRequest("Percepção", "Furtividade"))
    assert p.pool.spec == {6: 2, 10: 2}
    assert (p.keep_min, p.keep_max) == (1, 1)
    assert p.custos == {}


def test_conhecimento_zero_so_rola_instinto():
    p = planejar_pilha(ficha(), RollRequest("Percepção", "Medicina"))
    assert p.pool.spec == {6: 2}


def test_empenho_gasta_1d_e_obriga_manter_2():
    ch = ficha()
    s, ch_changes = iniciar_rolagem(ch, RollRequest("Reação", empenho=True), random.Random(1))
    assert s.plan.keep_min == s.plan.keep_max == 2
    assert [(c.campo, c.antes, c.depois) for c in ch_changes if c.campo == "d"] == [("d", 9, 8)]
    assert ch.d == 8


def test_rolagem_assimilada_todos_d12_gasta_e_mantem_2():
    ch = ficha()
    s, changes = iniciar_rolagem(ch, RollRequest("Reação", agir_por_instinto=True, instinto2="Percepção"),
                                 random.Random(1))
    assert s.plan.pool.spec == {12: 3 + 2}
    assert (s.plan.keep_min, s.plan.keep_max) == (2, 2)
    assert ch.e == 0


def test_rolagem_assimilada_sem_e_paga_2d():
    ch = ficha()
    ch.e = 0
    iniciar_rolagem(ch, RollRequest("Reação", agir_por_instinto=True, instinto2="Percepção"), random.Random(1))
    assert ch.d == 7


def test_rolagem_assimilada_sem_recursos_nao_cobra_nada():
    ch = ficha()
    ch.e = 0
    ch.d = 1
    with pytest.raises(RuleError):
        iniciar_rolagem(ch, RollRequest("Reação", agir_por_instinto=True, instinto2="Percepção"))
    assert (ch.d, ch.e) == (1, 0)          # nada foi cobrado


def test_rolagem_assimilada_exige_segundo_instinto_e_proibe_pratica():
    ch = ficha()
    with pytest.raises(RuleError):
        planejar_pilha(ch, RollRequest("Reação", agir_por_instinto=True))
    with pytest.raises(RuleError):
        planejar_pilha(ch, RollRequest("Reação", "Armas", agir_por_instinto=True, instinto2="Percepção"))
    with pytest.raises(RuleError):
        planejar_pilha(ch, RollRequest("Reação", instinto2="Percepção"))
    with pytest.raises(RuleError):
        planejar_pilha(ch, RollRequest("Armas"))


def test_origem_adiciona_dado_opcional_e_so_uma_vez_por_sessao():
    ch = ficha()
    req = RollRequest("Reação", origens=["ocupacao"])
    s, _ = iniciar_rolagem(ch, req, random.Random(2))
    assert (s.plan.keep_min, s.plan.keep_max) == (1, 2)
    assert ch.origem_usada["ocupacao"]
    with pytest.raises(RuleError):
        planejar_pilha(ch, req)


def test_manter_valida_quantidade_e_selecao():
    ch = ficha()
    s = sessao(ch, RollRequest("Reação", empenho=True), [(6, 3), (6, 6), (6, 4)])
    with pytest.raises(RuleError):
        s.manter([2])                    # precisa de 2
    with pytest.raises(RuleError):
        s.manter([1, 2, 3])
    with pytest.raises(RuleError):
        s.manter([2, 9])                 # dado inexistente
    with pytest.raises(RuleError):
        s.manter([2, 2])                 # repetido
    s.manter([2, 3])
    assert s.resultado()["A"] == 1 and s.resultado()["C"] == 1


def test_resultado_antes_de_manter_levanta_erro():
    s = sessao(ficha(), RollRequest("Reação"), [(6, 6)])
    with pytest.raises(RuleError):
        s.resultado()


def test_somente_dados_mantidos_contam():
    s = sessao(ficha(), RollRequest("Percepção", "Furtividade"), [(6, 3), (6, 4), (10, 10), (10, 8)])
    s.manter([3])
    r = s.resultado()
    assert (r["A"], r["B"], r["C"]) == (2, 0, 1)      # AAC


def test_b_anula_c_so_em_acao_simples():
    ch = ficha()
    s = sessao(ch, RollRequest("Reação"), [(6, 5)])      # BC
    s.manter([1])
    assert any(a.codigo == "b_anula_c" for a in s.ajustes_disponiveis())
    s.aplicar("b_anula_c")
    r = s.resultado()
    assert (r["A"], r["B"], r["C"]) == (0, 0, 0)
    s2 = sessao(ch, RollRequest("Reação", acao_em_conflito=True), [(6, 5)])
    s2.manter([1])
    assert not any(a.codigo == "b_anula_c" for a in s2.ajustes_disponiveis())


def test_b_nao_pode_ser_gasto_alem_do_disponivel():
    s = sessao(ficha(), RollRequest("Reação"), [(6, 5)])  # B=1, C=1
    s.manter([1])
    s.aplicar("b_anula_c")
    with pytest.raises(RuleError):
        s.aplicar("b_anula_c")


def test_penalidade_de_saude_remove_A_e_pode_ser_ignorada_com_b():
    ch = ficha()
    ch.s_perdidos = ch.s_por_nivel * 2          # S4 (Laceração)
    assert ch.nivel_saude == 4
    s = sessao(ch, RollRequest("Reação"), [(12, 11)])   # ABBC
    s.manter([1])
    assert s.resultado()["A"] == 0                       # 1 A − 1 penalidade
    s.aplicar("b_ignora_penalidade")
    r = s.resultado()
    assert (r["A"], r["B"]) == (1, 1)


def test_perseverancia_gasta_d_e_ignora_penalidade():
    ch = ficha()
    ch.s_perdidos = ch.s_por_nivel * 3          # S3
    s = sessao(ch, RollRequest("Reação"), [(6, 6)])
    s.manter([1])
    assert s.resultado()["A"] == 0
    changes = s.aplicar("perseverancia")
    assert ch.d == 8 and changes[0].antes == 9
    assert s.resultado()["A"] == 1


def test_s2_cobra_1d_para_agir_e_mantem_penalidade():
    ch = ficha()
    ch.s_perdidos = ch.s_por_nivel * 4          # S2
    assert ch.nivel_saude == 2
    s, ch_changes = iniciar_rolagem(ch, RollRequest("Reação"), random.Random(3))
    assert ch.d == 8
    assert s.pen.penalidade_a == 2


def test_mutacao_anula_c_e_adiciona_a_passivos():
    ch = ficha()
    ch.mutacoes = ["EV-2-3"]        # Preciso (Reativa): anula C em testes de Reação
    s = sessao(ch, RollRequest("Reação"), [(6, 5)])      # BC
    s.manter([1])
    r = s.resultado()
    assert r["C"] == 0 and r["B"] == 1


def test_mutacao_ativavel_com_e_adiciona_A_e_cobra_e():
    ch = ficha()
    ch.mutacoes = ["EV-2-2"]        # Rápido: usa 1 e para adicionar A
    s = sessao(ch, RollRequest("Reação"), [(6, 3)])
    s.manter([1])
    assert any(a.codigo.startswith("ativar_e") for a in s.ajustes_disponiveis())
    s.aplicar("ativar_e:Rápido")
    assert ch.e == 0 and s.resultado()["A"] == 1
    assert not any(a.codigo.startswith("ativar_e") for a in s.ajustes_disponiveis())


def test_mutacao_troca_d6_por_d10_e_bonus_de_aptidao_ultrapassa_limite():
    ch = ficha(Reação=5)
    ch.mutacoes = ["EV-2-1", "EV-2-6"]   # Ligeiro (+1 Reação) e Celeridade (d6 -> d10)
    assert ch.aptidao("Reação") == 6
    p = planejar_pilha(ch, RollRequest("Reação"))
    assert p.pool.spec == {10: 6}


def test_mutacao_dado_adicional_obrigatorio():
    ch = ficha()
    ch.mutacoes = ["EV-A-2"]    # Consciência: mantém 1 dado adicional em Percepção
    p = planejar_pilha(ch, RollRequest("Percepção"))
    assert p.keep_min == p.keep_max == 2
    p2 = planejar_pilha(ch, RollRequest("Reação"))
    assert p2.keep_min == 1


def test_limite_de_dados_na_pilha():
    ch = ficha(Reação=5)
    ch.aptidoes.update({"Armas": 5})
    ch.mutacoes = ["EV-2-1"] * 1
    assert planejar_pilha(ch, RollRequest("Reação", "Armas")).pool.total() == 11
