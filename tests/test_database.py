import pytest

from database.connection import Database
from systems.characters import novo_personagem
from systems.permissions import eh_assimilador, pode_editar_aptidoes, pode_ver_ficha
from systems import conflicts
from systems.resources import RuleError


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.db")
    yield d
    d.close()


def test_persistencia_entre_reinicios(tmp_path):
    p = tmp_path / "a.db"
    db1 = Database(p)
    ch = novo_personagem(10, 20, "Maria")
    ch.mutacoes = ["EV-2-1"]
    ch.d = 4
    db1.salvar_personagem(ch)
    db1.registrar_rolagem(guild_id=10, channel_id=1, user_id=20, ch=ch, aptidoes=["Reação"], descricao="x",
                          dados=[{"sides": 6, "face": 6}], mantidos=[1], resultado={"A": 1})
    db1.close()
    db2 = Database(p)                     # "reinício"
    ch2 = db2.personagem_do_jogador(10, 20)
    assert ch2.nome == "Maria" and ch2.d == 4 and ch2.mutacoes == ["EV-2-1"]
    assert len(db2.historico_rolagens(10)) == 1
    db2.close()


def test_um_personagem_por_jogador_por_servidor(db):
    db.salvar_personagem(novo_personagem(1, 1, "A"))
    with pytest.raises(ValueError):
        db.salvar_personagem(novo_personagem(1, 1, "B"))
    db.salvar_personagem(novo_personagem(2, 1, "B"))        # outro servidor: ok


def test_atualizar_e_excluir(db):
    ch = db.salvar_personagem(novo_personagem(1, 1, "A"))
    ch.d = 3
    db.salvar_personagem(ch)
    assert db.personagem_por_id(ch.id).d == 3
    db.excluir_personagem(ch.id)
    assert db.personagem_do_jogador(1, 1) is None


def test_historico_filtros_e_administrativas(db):
    ch = db.salvar_personagem(novo_personagem(1, 1, "A"))
    kw = dict(guild_id=1, channel_id=1, descricao="", dados=[], mantidos=[], resultado={})
    db.registrar_rolagem(user_id=1, ch=ch, aptidoes=["Reação"], **kw)
    db.registrar_rolagem(user_id=9, ch=None, aptidoes=[], administrativa=True, **kw)
    assert len(db.historico_rolagens(1)) == 1
    assert len(db.historico_rolagens(1, incluir_administrativas=True)) == 2
    assert len(db.historico_rolagens(1, user_id=9)) == 0
    assert db.rolagem(1, 1) is not None and db.rolagem(2, 1) is not None and db.rolagem(99, 1) is None
    assert db.rolagem(1, 777) is None   # outro servidor não enxerga


def test_log_de_alteracoes_e_config(db):
    ch = db.salvar_personagem(novo_personagem(1, 1, "A"))
    db.log(1, ch.id, 5, "dano", "3 s")
    assert db.historico_ficha(ch.id)[0]["evento"] == "dano"
    assert db.cargo_assimilador(1) is None
    db.definir_cargo_assimilador(1, 77)
    db.definir_cargo_assimilador(1, 88)
    assert db.cargo_assimilador(1) == 88


def test_conflito_persistente(db):
    c = conflicts.novo_conflito("Emboscada", "Chegar ao refúgio", 7)
    cid = db.criar_conflito(1, 5, "Emboscada", c)
    got_id, data = db.conflito_ativo(1, 5)
    conflicts.adicionar(data, "ameaca", "Matilha")
    conflicts.investir(data, "principal", 1, 2)
    db.salvar_conflito(got_id, data)
    assert db.conflito_ativo(1, 5)[1]["principais"][0]["progresso"] == 2
    db.salvar_conflito(cid, data, ativo=False)
    assert db.conflito_ativo(1, 5) is None


def test_permissoes():
    base = dict(cargo_configurado=10, cargos_do_membro={1, 2}, gerencia_servidor=False, administrador=False)
    assert not eh_assimilador(**base)
    assert eh_assimilador(**{**base, "cargos_do_membro": {10}})
    assert eh_assimilador(**{**base, "administrador": True})
    assert eh_assimilador(**{**base, "gerencia_servidor": True})
    assert not eh_assimilador(**{**base, "cargo_configurado": None, "cargos_do_membro": {10}})
    assert pode_ver_ficha(assimilador=False, solicitante_id=1, dono_id=1)
    assert not pode_ver_ficha(assimilador=False, solicitante_id=2, dono_id=1)
    assert pode_ver_ficha(assimilador=True, solicitante_id=2, dono_id=1)
    assert pode_editar_aptidoes(assimilador=False, criacao_concluida=False)
    assert not pode_editar_aptidoes(assimilador=False, criacao_concluida=True)
    assert pode_editar_aptidoes(assimilador=True, criacao_concluida=True)


def test_conflitos_validacoes():
    c = conflicts.novo_conflito("X", "Y", 3)
    with pytest.raises(RuleError):
        conflicts.novo_conflito("", "Y")
    with pytest.raises(RuleError):
        conflicts.novo_conflito("X", "Y", 0)
    with pytest.raises(RuleError):
        conflicts.ativacao_de_ameaca(c, 1)
    conflicts.adicionar(c, "ameaca", "Lobo")
    conflicts.ativacao_de_ameaca(c, 1)
    conflicts.neutralizar(c, 1)
    with pytest.raises(RuleError):
        conflicts.ativacao_de_ameaca(c, 1)
    conflicts.investir(c, "principal", 1, -5)
    assert c["principais"][0]["progresso"] == 0
    assert conflicts.proxima_rodada(c) == 2


def test_objetivos_cumprimento_e_transferencia():
    c = conflicts.novo_conflito("Bloqueio", "Romper o bloqueio", 7)
    conflicts.adicionar_objetivo(c, "principal", "Fuga", 2, fuga=True)
    conflicts.adicionar_objetivo(c, "secundario", "Obter informações", 3)
    r = conflicts.investir(c, "principal", 1, 6)
    assert not r["cumprido"] and not r["encerra_conflito"]
    r = conflicts.investir(c, "secundario", 1, 3)
    assert r["cumprido"] and not r["encerra_conflito"]      # secundário não encerra
    conflicts.transferir(c, ("principal", 1), ("principal", 2), 2)   # Adaptar Ação Anterior
    assert c["principais"][0]["progresso"] == 4 and c["principais"][1]["progresso"] == 2
    assert c["principais"][1]["cumprido"]
    assert len(conflicts.resolvido(c)) == 1
    r = conflicts.investir(c, "principal", 1, 3)
    assert r["encerra_conflito"]
    with pytest.raises(RuleError):
        conflicts.transferir(c, ("principal", 2), ("principal", 2), 1)
    with pytest.raises(RuleError):
        conflicts.transferir(c, ("secundario", 1), ("principal", 1), 99)
    with pytest.raises(RuleError):
        conflicts.adicionar_objetivo(c, "secundario", "X", 1, fuga=True)
    with pytest.raises(RuleError):
        conflicts.investir(c, "principal", 9, 1)
