import pytest

from systems.characters import novo_personagem
from systems.resources import (RuleError, aplicar_tratamento_medico, clareza_de_proposito, concluir_assimilacao,
                               dano, gastar_d, gastar_e, penalidade_de_saude, perder_d, recuperacao,
                               recuperar_d, recuperar_e_fim_de_cena, repouso_completo, definir_cabo_de_guerra)


def ficha(pot=2, res=3, D=9):
    ch = novo_personagem(1, 1, "T", D=D)
    ch.aptidoes.update({"Potência": pot, "Resolução": res})
    return ch


# ------------------------------------------------------------- Cabo de Guerra
def test_padrao_D9_E1_soma_10():
    ch = novo_personagem(1, 1, "X")
    assert (ch.D, ch.E, ch.d, ch.e) == (9, 1, 9, 1)
    assert ch.D + ch.E == 10 and ch.teste_pendente


def test_cabo_de_guerra_variavel():
    ch = novo_personagem(1, 1, "X", D=7)
    assert (ch.D, ch.E, ch.e) == (7, 3, 3)
    with pytest.raises(ValueError):
        novo_personagem(1, 1, "X", D=11)
    assert novo_personagem(1, 1, "X", D=10).teste_pendente is False


def test_nao_gasta_mais_d_do_que_possui():
    ch = ficha()
    ch.d = 2
    with pytest.raises(RuleError):
        gastar_d(ch, 3)
    assert ch.d == 2


def test_gastar_ultimo_d_entra_em_estado_suscetivel_e_bloqueia_gasto():
    ch = ficha()
    ch.d = 1
    gastar_d(ch, 1)
    assert ch.d == 0 and ch.suscetivel
    with pytest.raises(RuleError):
        gastar_d(ch, 1)


def test_perda_com_pontos_zerados_reduz_nivel():
    ch = ficha()
    ch.d = 0
    ch.suscetivel = True
    ch.teste_pendente = False
    ch.e = 0
    ch.mutacoes = []
    ch_changes = perder_d(ch, 1)
    assert (ch.D, ch.E) == (8, 2)
    assert ch.D + ch.E == 10
    assert ch.d == 8                    # nível inferior começa completo
    assert ch.e == 1                    # novo e utilizável de imediato
    assert ch.suscetivel and ch.teste_pendente
    assert any(c.campo == "D" and (c.antes, c.depois) == (9, 8) for c in ch_changes)


def test_perda_de_d_que_zera_ativa_suscetivel_sem_perder_nivel():
    ch = ficha()
    ch.d = 2
    perder_d(ch, 5)
    assert ch.d == 0 and ch.suscetivel and ch.D == 9


def test_nivel_zero_nao_pode_cair_mais():
    ch = ficha(D=0)
    ch.d = 0
    with pytest.raises(RuleError):
        perder_d(ch, 1)


def test_nivel_e_ponto_nao_se_confundem():
    ch = ficha()
    gastar_d(ch, 3)
    assert ch.D == 9 and ch.d == 6


def test_gastar_e_usa_e_e_paga_2d_quando_falta():
    ch = ficha()
    gastar_e(ch, 1)
    assert ch.e == 0
    r = gastar_e(ch, 1)
    assert ch.d == 7 and any(c.campo == "d" for c in r)


def test_gastar_e_sem_recursos_nao_altera_nada():
    ch = ficha()
    ch.e, ch.d = 0, 1
    with pytest.raises(RuleError):
        gastar_e(ch, 1)
    assert (ch.e, ch.d) == (0, 1)


def test_gastar_e_em_estado_suscetivel_sem_e_proibido():
    ch = ficha()
    ch.e, ch.d, ch.suscetivel = 0, 5, True
    with pytest.raises(RuleError):
        gastar_e(ch, 1)


def test_e_se_recupera_a_cada_cena_ate_o_nivel():
    ch = ficha(D=7)
    ch.e = 0
    recuperar_e_fim_de_cena(ch)
    assert ch.e == 3


def test_recuperar_d_nao_passa_do_nivel_e_limpa_suscetivel():
    ch = ficha()
    ch.d, ch.suscetivel, ch.teste_pendente = 0, True, False
    recuperar_d(ch, 20)
    assert ch.d == 9 and not ch.suscetivel


def test_suscetivel_permanece_com_assimilacao_em_andamento():
    ch = ficha()
    ch.d, ch.suscetivel, ch.teste_pendente = 0, True, True
    recuperar_d(ch, 3)
    assert ch.suscetivel
    ch.teste_pendente = False
    ch.pool_assimilacao = {"A": 1}
    with pytest.raises(RuleError):
        concluir_assimilacao(ch)
    concluir_assimilacao(ch, forcar=True)
    assert not ch.suscetivel


def test_clareza_de_proposito():
    ch = ficha(D=7)
    clareza_de_proposito(ch, "nivel")
    assert (ch.D, ch.E) == (8, 2)
    with pytest.raises(RuleError):
        clareza_de_proposito(ch, "neutralizar_c")      # não há C
    ch2 = ficha(D=10)
    with pytest.raises(RuleError):
        clareza_de_proposito(ch2, "nivel")


def test_definir_cabo_mantem_soma_10():
    ch = ficha()
    definir_cabo_de_guerra(ch, 4)
    assert (ch.D, ch.E, ch.d) == (4, 6, 4)


# ------------------------------------------------------------------- Saúde
def test_pontos_de_saude_por_nivel_formula_do_livro():
    ch = ficha(pot=2, res=3)
    assert ch.s_por_nivel == 6                      # exemplo do livro: 1+2+3
    assert ch.nivel_saude == 6 and ch.pontos_saude_nivel == 6


def test_dano_marca_da_direita_para_esquerda_e_excedente_passa_ao_proximo_nivel():
    ch = ficha()
    dano(ch, 4)
    assert (ch.nivel_saude, ch.pontos_saude_nivel) == (6, 2)
    dano(ch, 2)                                      # esgota o S6
    assert (ch.nivel_saude, ch.pontos_saude_nivel) == (5, 6)
    dano(ch, 8)                                      # 6 esgotam S5, 2 vão pro S4
    assert (ch.nivel_saude, ch.pontos_saude_nivel) == (4, 4)


def test_morte_ao_esgotar_todos_os_pontos_e_dano_excessivo_nao_estoura():
    ch = ficha()
    dano(ch, 1000)
    assert ch.morto and ch.nivel_saude == 0
    with pytest.raises(RuleError):
        dano(ch, 1)


def test_dano_invalido():
    with pytest.raises(RuleError):
        dano(ficha(), 0)


@pytest.mark.parametrize("nivel,pen,d,b", [(6, 0, 0, 0), (5, 0, 0, 0), (4, 1, 0, 1), (3, 1, 0, 1),
                                           (2, 2, 1, 1), (1, 2, 1, 2)])
def test_penalidades_por_nivel(nivel, pen, d, b):
    ch = ficha()
    ch.s_perdidos = (6 - nivel) * ch.s_por_nivel
    p = penalidade_de_saude(ch)
    assert p.nivel == nivel
    assert (p.penalidade_a, p.custo_d_para_agir, p.b_para_ignorar) == (pen, d, b)
    assert p.exige_bb_para_sucesso == (nivel == 1)


def test_mutacao_resistente_ignora_penalidade_do_s4():
    ch = ficha()
    ch.mutacoes = ["EV-8-1"]
    ch.s_perdidos = 2 * ch.s_por_nivel
    assert penalidade_de_saude(ch).penalidade_a == 0
    ch.s_perdidos = 3 * ch.s_por_nivel
    assert penalidade_de_saude(ch).penalidade_a == 1


def test_mutacao_vigoroso_aumenta_pontos_por_nivel():
    ch = ficha()
    ch.mutacoes = ["EV-8-3"]
    assert ch.s_por_nivel == 7


# ------------------------------------------------------------- Recuperação
def test_recuperacao_repouso_regenera_potencia_mais_1():
    ch = ficha(pot=2)
    dano(ch, 5)
    recuperacao(ch, "repouso")
    assert ch.s_perdidos == 2


def test_recuperacao_diaria_x_semanal_x_impossivel():
    ch = ficha()
    ch.s_perdidos = 2 * ch.s_por_nivel          # S4 -> semanal
    with pytest.raises(RuleError):
        recuperacao(ch, "repouso")
    recuperacao(ch, "semana")
    ch.s_perdidos = 4 * ch.s_por_nivel          # S2 -> sem recuperação natural
    for t in ("repouso", "semana"):
        with pytest.raises(RuleError):
            recuperacao(ch, t)


def test_tratamento_medico_sobe_nivel_efetivo():
    ch = ficha()
    ch.s_perdidos = 4 * ch.s_por_nivel          # S2
    aplicar_tratamento_medico(ch, 2, 0)          # +2 níveis => efetivo 4
    r = recuperacao(ch, "semana")
    assert ch.s_perdidos < 4 * ch.s_por_nivel
    # com tratamento a regeneração é Potência + Resolução (pág. 52)
    assert any(c.campo == "s" for c in r)


def test_mutacao_resiliente_recupera_s2_em_uma_semana_e_restauracao_dobra():
    ch = ficha(pot=1, res=1)
    ch.mutacoes = ["EV-8-2", "EV-8-4"]
    ch.s_perdidos = 4 * ch.s_por_nivel
    antes = ch.s_perdidos
    recuperacao(ch, "semana")
    assert antes - ch.s_perdidos == (1 + 1) * 2


def test_recuperacao_com_saude_cheia_ou_morto():
    ch = ficha()
    with pytest.raises(RuleError):
        recuperacao(ch, "repouso")
    dano(ch, 1000)
    with pytest.raises(RuleError):
        recuperacao(ch, "repouso")


def test_repouso_completo_recupera_d_1_mais_resolucao_e_saude():
    ch = ficha(pot=2, res=3)
    ch.d = 2
    dano(ch, 3)
    repouso_completo(ch)
    assert ch.d == 6 and ch.s_perdidos == 0
