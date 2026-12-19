import pytest

from systems import aptitudes as apt
from systems.characters import Character, novo_personagem, validar_criacao_completa
import json
from pathlib import Path

CAT = {c["nome"]: c for c in json.loads((Path(__file__).parent.parent / "data/caracteristicas.json").read_text())["caracteristicas"]}


def completo():
    ch = novo_personagem(1, 2, "João Grilo")
    ch.evento_marcante, ch.ocupacao = "Sobrevivente", "Mecânico"
    ch.propositos_pessoais = ["Achar a família", "Ver o mar"]
    ch.aptidoes.update({"Potência": 2, "Resolução": 3, "Reação": 1, "Percepção": 1, "Sagacidade": 1, "Influência": 1})
    ch.aptidoes.update({"Armas": 2, "Atletismo": 2, "Manufaturas": 2, "Furtividade": 1})
    return ch


def test_listas_de_aptidoes_do_livro():
    assert len(apt.INSTINTOS) == len(apt.CONHECIMENTOS) == len(apt.PRATICAS) == 6
    assert apt.INSTINTOS == ["Influência", "Percepção", "Potência", "Reação", "Resolução", "Sagacidade"]
    assert "Medicina" in apt.CONHECIMENTOS and "Furtividade" in apt.PRATICAS


def test_normalizar_nomes():
    assert apt.normalizar("percepcao") == "Percepção"
    assert apt.normalizar("SOBREVIVENCIA") == "Sobrevivência"
    assert apt.normalizar("magia") is None


def test_criacao_valida():
    assert validar_criacao_completa(completo(), CAT) == []


def test_criacao_instintos_fora_do_limite():
    ch = completo()
    ch.aptidoes["Potência"] = 4
    assert any("máximo 3" in e for e in validar_criacao_completa(ch, CAT))
    ch.aptidoes["Potência"] = 0
    assert any("mínimo 1" in e for e in validar_criacao_completa(ch, CAT))


def test_criacao_pontos_de_conhecimento_e_pratica():
    ch = completo()
    ch.aptidoes["Medicina"] = 2
    assert any("limite 7" in e for e in validar_criacao_completa(ch, CAT))


def test_caracteristicas_e_orcamento():
    ch = completo()
    ch.caracteristicas = ["Agricultor", "Viajado", "Piloto"]      # 3 pts
    assert validar_criacao_completa(ch, CAT) == []
    ch.caracteristicas = ["Mira Fatal", "Motivar Aliado"]         # 10 pts
    assert any("excedem 7" in e for e in validar_criacao_completa(ch, CAT))
    ch.caracteristicas = ["Inventada"]
    assert any("desconhecida" in e for e in validar_criacao_completa(ch, CAT))


def test_aptidao_acima_de_2_custa_2x_o_nivel_do_orcamento_de_experiencia():
    ch = completo()
    ch.aptidoes["Armas"] = 3        # nível 3 custa 6 pts (pág. 83)
    assert validar_criacao_completa(ch, CAT) == []
    ch.caracteristicas = ["Agricultor", "Viajado"]
    assert any("excedem 7" in e for e in validar_criacao_completa(ch, CAT))


def test_ficha_exige_origens_e_propositos():
    ch = novo_personagem(1, 1, "X")
    erros = validar_criacao_completa(ch, CAT)
    assert any("Evento" in e for e in erros) and any("Propósitos" in e for e in erros)


def test_nome_obrigatorio():
    with pytest.raises(ValueError):
        novo_personagem(1, 1, "   ")


def test_serializacao_roundtrip():
    ch = completo()
    ch.mutacoes = ["EV-2-1"]
    ch2 = Character.from_json(ch.to_json())
    assert ch2.to_dict() == ch.to_dict()
    assert ch2.aptidao("Reação") == ch.aptidoes["Reação"] + 1


def test_campos_fora_do_escopo_nao_existem():
    campos = set(Character.__dataclass_fields__)
    assert not {c for c in campos if "xp" in c.lower() or "invent" in c.lower() or "equip" in c.lower()}


def test_requisitos_de_caracteristicas():
    from systems.characters import requisitos_atendidos as ok
    ch = completo()
    assert ok(ch, "") is True
    assert ok(ch, "Potência 2+") is True and ok(ch, "Potência 3+") is False
    assert ok(ch, "Potência 2+ e Resolução 3+") is True
    assert ok(ch, "Potência 2+ e Resolução 4+") is False
    assert ok(ch, "Geografia ou Armas 2+") is True            # Armas 2
    assert ok(ch, "Influência 2+ e Expressão ou Furtividade 1+") is False
    assert ok(ch, "Assimilação 2+") is False
    ch.D = 8
    assert ok(ch, "Assimilação 2+") is True
    assert ok(ch, "texto estranho") is None
    assert ok(ch, "Magia 2+") is None
    # todos os requisitos do catálogo são interpretáveis
    assert all(ok(ch, c["requisitos"]) is not None for c in CAT.values())
