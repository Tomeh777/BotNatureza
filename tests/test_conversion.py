import pytest

from systems.conversion import Symbols, convert_face, convert_many, face_symbols, full_table

# Tabela transcrita independentemente da implementação (Livro pág. 43).
OFICIAL = {
    6:  ["", "", "C", "C", "BC", "A"],
    10: ["", "", "C", "C", "BC", "A", "AA", "AB", "ABC", "AAC"],
    12: ["", "", "C", "C", "BC", "A", "AA", "AB", "ABC", "AAC", "ABBC", "CC"],
}


@pytest.mark.parametrize("lados", [6, 10, 12])
def test_todas_as_faces_conforme_tabela_oficial(lados):
    for face, esperado in enumerate(OFICIAL[lados], 1):
        assert face_symbols(lados, face) == esperado, f"d{lados} face {face}"


def test_tabela_tem_exatamente_as_faces_dos_dados():
    t = full_table()
    assert {k: len(v) for k, v in t.items()} == {6: 6, 10: 10, 12: 12}


def test_so_gera_simbolos_a_b_c():
    for lados, tab in full_table().items():
        for s in tab.values():
            assert set(s) <= {"A", "B", "C"}


def test_contagem_de_simbolos_por_dado_bate_com_o_livro():
    """Cada d6 tem 1 A, 1 B, 4... conferido por contagem total de símbolos."""
    def total(l):
        return {s: sum(v.count(s) for v in full_table()[l].values()) for s in "ABC"}
    assert total(6) == {"A": 1, "B": 1, "C": 3}
    assert total(10) == {"A": 7, "B": 3, "C": 5}
    assert total(12) == {"A": 8, "B": 5, "C": 8}


def test_convert_face_e_soma():
    assert convert_face(12, 11) == Symbols(1, 2, 1)
    assert convert_face(12, 12) == Symbols(0, 0, 2)
    assert convert_face(10, 1) == Symbols()
    assert convert_many([(6, 6), (10, 10), (12, 11)]) == Symbols(1 + 2 + 1, 2, 1 + 1)


@pytest.mark.parametrize("lados,face", [(6, 7), (10, 11), (12, 13), (6, 0), (8, 1), (20, 5)])
def test_faces_e_dados_invalidos(lados, face):
    with pytest.raises(ValueError):
        convert_face(lados, face)
