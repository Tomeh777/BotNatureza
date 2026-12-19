import random

import pytest

from systems.dice import MAX_DICE, parse_notation, roll_pool, dice_from_faces


def test_notacao_do_livro_36_21_22():
    p = parse_notation("36 21 22")
    assert p.spec == {6: 3, 10: 2, 12: 2}
    assert p.total() == 7


@pytest.mark.parametrize("txt,spec", [
    ("3d6 2d10 2d12", {6: 3, 10: 2, 12: 2}),
    ("3d6+2d10", {6: 3, 10: 2}),
    ("2d12", {12: 2}),
    ("16", {6: 1}),
    ("11", {10: 1}),
    ("12", {12: 1}),
])
def test_notacoes_validas(txt, spec):
    assert parse_notation(txt).spec == spec


@pytest.mark.parametrize("txt", ["", "abc", "3d8", "30", "36 2", "7", "0d6", "3x6", "3d6 xx", "36 29"])
def test_notacoes_invalidas(txt):
    with pytest.raises(ValueError):
        parse_notation(txt)


def test_limite_de_dados():
    with pytest.raises(ValueError):
        parse_notation(f"{MAX_DICE + 1}d6")
    assert parse_notation(f"{MAX_DICE}d6").total() == MAX_DICE


def test_rolagem_respeita_faixa_de_cada_dado_e_a_quantidade():
    rng = random.Random(1)
    dice = roll_pool(parse_notation("36 21 22"), rng)
    assert len(dice) == 7
    assert [d.index for d in dice] == list(range(1, 8))
    for d in dice:
        assert 1 <= d.face <= d.sides


def test_rolagem_deterministica_com_rng_semeado():
    a = roll_pool(parse_notation("5d6 3d10 2d12"), random.Random(42))
    b = roll_pool(parse_notation("5d6 3d10 2d12"), random.Random(42))
    assert [(d.sides, d.face) for d in a] == [(d.sides, d.face) for d in b]


def test_todas_as_faces_sao_alcancaveis():
    rng = random.Random(7)
    for lados in (6, 10, 12):
        vistas = {d.face for _ in range(300) for d in roll_pool(parse_notation(f"1d{lados}"), rng)}
        assert vistas == set(range(1, lados + 1))


def test_dice_from_faces_converte_para_simbolos():
    dice = dice_from_faces([(6, 6), (10, 9), (12, 11)])
    assert [d.text for d in dice] == ["A", "ABC", "ABBC"]
