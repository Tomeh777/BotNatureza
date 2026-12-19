"""Recursos: Cabo de Guerra (Determinação/Assimilação), Saúde e Recuperação.

Todas as funções mudam o `Character` e devolvem uma lista de `Change`
(campo, antes, depois) para o bot mostrar "valor anterior → valor atualizado".
Levantam `RuleError` em operações inválidas (nada é alterado nesse caso).

Referências (Livro): Cabo de Guerra pág. 58; Determinação/Assimilação pág. 59;
Saúde pág. 65-67; Medicina pág. 52; Clareza de Propósito pág. 62; Estado
Suscetível pág. 81.
"""
from __future__ import annotations

from dataclasses import dataclass

from .characters import NIVEIS_SAUDE, Character
from .mutations import efeitos_do_personagem


class RuleError(Exception):
    """Operação proibida pelas regras."""


@dataclass
class Change:
    campo: str
    antes: object
    depois: object
    nota: str = ""

    def __str__(self) -> str:
        n = f" ({self.nota})" if self.nota else ""
        return f"{self.campo}: {self.antes} → {self.depois}{n}"


def _snap(ch: Character) -> dict:
    return {"D": ch.D, "E": ch.E, "d": ch.d, "e": ch.e, "S": ch.nivel_saude,
            "s": ch.pontos_saude_nivel, "suscetível": ch.suscetivel}


def _diff(antes: dict, ch: Character, notas: dict | None = None) -> list[Change]:
    depois = _snap(ch)
    return [Change(k, antes[k], depois[k], (notas or {}).get(k, ""))
            for k in antes if antes[k] != depois[k]]


# ============================================================ Determinação ====
def gastar_d(ch: Character, n: int = 1) -> list[Change]:
    """Gasta Pontos de Determinação (d). Proibido em Estado Suscetível (pág. 59/81)."""
    if n <= 0:
        raise RuleError("Quantidade inválida.")
    if ch.suscetivel:
        raise RuleError("Estado Suscetível: não é possível gastar Pontos de Determinação (pág. 59).")
    if ch.d < n:
        raise RuleError(f"Determinação insuficiente: tem {ch.d} d, precisa de {n} d.")
    antes = _snap(ch)
    ch.d -= n
    if ch.d == 0:
        ch.suscetivel = True          # gastou o último d (pág. 81)
    return _diff(antes, ch)


def perder_d(ch: Character, n: int = 1) -> list[Change]:
    """PERDA de d (dano emocional), diferente de gasto.

    Com pontos restantes: reduz d (zerar => Estado Suscetível).
    Com d já zerado: qualquer perda reduz 1 Nível de Determinação (D-1, E+1);
    o nível inferior começa completo mas SEM poder usar d até concluir a
    Assimilação; o novo ponto e pode ser usado de imediato (pág. 59/81).
    """
    if n <= 0:
        raise RuleError("Quantidade inválida.")
    antes = _snap(ch)
    notas: dict = {}
    if ch.d == 0:
        _queda_de_nivel(ch)
        notas["D"] = "perdeu 1 Nível — Teste de Assimilação necessário (pág. 124)"
    else:
        ch.d = max(0, ch.d - n)
        if ch.d == 0:
            ch.suscetivel = True
    return _diff(antes, ch, notas)


def _queda_de_nivel(ch: Character) -> None:
    if ch.D <= 0:
        raise RuleError("Determinação já está em Nível 0 (Assimilação 10).")
    ch.D -= 1
    ch.d = ch.D                 # nível inferior começa completo...
    ch.suscetivel = True        # ...mas sem poder usar d até completar a Assimilação
    ch.e += 1                   # novo ponto e utilizável imediatamente
    ch.teste_pendente = True


def recuperar_d(ch: Character, n: int) -> list[Change]:
    """Recupera n pontos d (até o Nível). Limpa Suscetível se não há Assimilação
    em andamento (DÚVIDA registrada: glossário diz 'até finalizar uma Recuperação';
    cap. 4 diz 'concluir o processo de Assimilação')."""
    if n <= 0:
        raise RuleError("Quantidade inválida.")
    antes = _snap(ch)
    ch.d = min(ch.D, ch.d + n)
    if ch.suscetivel and ch.d > 0 and not assimilacao_em_andamento(ch):
        ch.suscetivel = False
    return _diff(antes, ch)


def assimilacao_em_andamento(ch: Character) -> bool:
    return ch.teste_pendente or sum(ch.pool_assimilacao.values()) > 0


def concluir_assimilacao(ch: Character, forcar: bool = False) -> list[Change]:
    """Fim do processo de mutação: todos os pontos obtidos precisam ser gastos
    (pág. 124). Só então a personagem volta a poder usar d."""
    if ch.teste_pendente:
        raise RuleError("O Teste de Assimilação ainda não foi rolado.")
    if sum(ch.pool_assimilacao.values()) and not forcar:
        raise RuleError("Todos os pontos obtidos no Teste de Assimilação precisam ser gastos "
                        f"(restam {_pool_txt(ch.pool_assimilacao)}).")
    antes = _snap(ch)
    ch.pool_assimilacao = {}
    ch.suscetivel = False       # volta a poder usar d (pág. 81)
    return _diff(antes, ch)


def _pool_txt(p: dict) -> str:
    return " ".join(f"{p.get(s, 0)}{s}" for s in "ABC" if p.get(s, 0)) or "nada"


# ============================================================== Assimilação ===
def gastar_e(ch: Character, n: int = 1) -> list[Change]:
    """Gasta Pontos de Assimilação (e). Sem e disponível, cada e faltante é pago
    com 2 d (pág. 59). Esgotar e não tem consequência direta.

    ADAPTAÇÃO TÉCNICA: se há e parcial, usa-se o e existente e só o que falta é
    pago em d (o livro descreve apenas o caso 'sem Pontos de Assimilação')."""
    if n <= 0:
        raise RuleError("Quantidade inválida.")
    usar = min(ch.e, n)
    faltam = n - usar
    if faltam:
        if ch.suscetivel:
            raise RuleError("Sem e suficiente e em Estado Suscetível (não pode pagar com d).")
        if ch.d < 2 * faltam:
            raise RuleError(f"Sem e suficiente: faltam {faltam} e = {2 * faltam} d, "
                            f"mas só há {ch.d} d.")
    antes = _snap(ch)
    ch.e -= usar
    if faltam:
        ch.d -= 2 * faltam
        if ch.d == 0:
            ch.suscetivel = True
    return _diff(antes, ch, {"d": f"{2 * faltam} d pagaram {faltam} e"} if faltam else None)


def recuperar_e_fim_de_cena(ch: Character) -> list[Change]:
    """e são recuperados completamente ao final de cada cena (pág. 60)."""
    antes = _snap(ch)
    ch.e = ch.E
    return _diff(antes, ch)


def clareza_de_proposito(ch: Character, opcao: str) -> list[Change]:
    """Pág. 62. opcao: 'nivel' (recuperar 1 Nível D) ou 'neutralizar_c'."""
    antes = _snap(ch)
    if opcao == "nivel":
        if ch.D >= 10:
            raise RuleError("Determinação já está no Nível 10.")
        ch.D += 1
        ch.d = min(ch.d, ch.D)
        ch.e = min(ch.e, ch.E)
        return _diff(antes, ch, {"D": "Clareza de Propósito (DÚVIDA: pontos d mantidos, teto sobe 1)"})
    if opcao == "neutralizar_c":
        if ch.c_acumuladas <= 0:
            raise RuleError("Não há C em Assimilações Inoportunas para neutralizar.")
        ch.c_neutralizadas += 1
        return [Change("C acumuladas (Inoportunas)", ch.c_acumuladas + 1, ch.c_acumuladas,
                       "efeito negativo só some após remoção total da mutação")]
    raise RuleError("Opção inválida (use 'nivel' ou 'neutralizar_c').")


def definir_cabo_de_guerra(ch: Character, D: int) -> list[Change]:
    """Ajuste administrativo (Assimilador). Mantém D + E = 10 (pág. 58)."""
    if not 0 <= D <= 10:
        raise RuleError("D deve estar entre 0 e 10.")
    antes = _snap(ch)
    ch.D = D
    ch.d = min(ch.d, D)
    ch.e = min(ch.e, ch.E)
    return _diff(antes, ch)


# ================================================================== Saúde =====
def dano(ch: Character, n: int) -> list[Change]:
    """Dano em pontos s. Excedente passa para o Nível seguinte (pág. 66).
    Esgotar todos os pontos = morte. Novo dano anula o tratamento médico (pág. 52)."""
    if n <= 0:
        raise RuleError("Dano deve ser positivo.")
    if ch.morto:
        raise RuleError("A personagem já está morta.")
    antes = _snap(ch)
    ch.s_perdidos = min(ch.s_total, ch.s_perdidos + n)
    ch.tratamento_medico = 0
    return _diff(antes, ch, {"S": "MORTE" if ch.morto else ""})


def curar_pontos(ch: Character, n: int) -> list[Change]:
    """Cura administrativa de pontos s (ex.: ferramenta do Assimilador)."""
    if n <= 0:
        raise RuleError("Quantidade inválida.")
    if ch.morto:
        raise RuleError("Personagem morta não pode ser curada.")
    antes = _snap(ch)
    ch.s_perdidos = max(0, ch.s_perdidos - n)
    return _diff(antes, ch)


@dataclass
class PenalidadeSaude:
    nivel: int
    nome: str
    penalidade_a: int          # A removidos de todos os testes
    custo_d_para_agir: int     # d por rodada/ação (S2 e S1)
    b_para_ignorar: int        # B para ignorar a penalidade (BB no S1)
    pode_anular_com_d: bool    # Perseverança anula penalidade (S4/S3)
    exige_bb_para_sucesso: bool
    aviso: str


def penalidade_de_saude(ch: Character) -> PenalidadeSaude:
    """Pág. 65-67 + glossário pág. 141.

    DÚVIDA (discrepância do livro): pág. 66 diz que no S2 'somente através do uso
    de 1 d é possível agir sem sofrer penalidade'; pág. 67 diz que no S2 e S1 o d é
    necessário para agir *mantendo* as penalidades. Implementado conforme pág. 67
    + tabela da pág. 65 (S2: 'Menos AA em todos os testes')."""
    S = ch.nivel_saude
    nome = NIVEIS_SAUDE.get(S, "Morto")
    efs = efeitos_do_personagem(ch.mutacoes)
    if S >= 5 or S == 0:
        return PenalidadeSaude(S, nome, 0, 0, 0, False, False, "")
    if S in (4, 3):
        pen = 1
        if S == 4 and any(e.kind == "ignore_s4" for e in efs):
            pen = 0
        return PenalidadeSaude(S, nome, pen, 0, 1, True, False, "")
    if S == 2:
        return PenalidadeSaude(S, nome, 2, 1, 1, False, False,
                               "Incapaz de agir, mas consciente: agir custa 1 d (penalidade mantida).")
    return PenalidadeSaude(S, nome, 2, 1, 2, False, True,
                           "Inconsciente: manter consciência custa 1 d/rodada; Ação com teste exige BB.")


def _nivel_efetivo(ch: Character) -> int:
    return max(1, min(6, ch.nivel_saude + ch.tratamento_medico))


def aplicar_tratamento_medico(ch: Character, a_mantidos: int, c_mantidas: int) -> list[Change]:
    """Teste de Medicina (pág. 52): cada A sobe o nível p/ fins de Tempo de
    Recuperação, cada C o reduz. Vale até cura definitiva ou novo dano."""
    antes = ch.tratamento_medico
    ch.tratamento_medico = a_mantidos - c_mantidas
    return [Change("Bônus de nível p/ Tempo de Recuperação", antes, ch.tratamento_medico,
                   f"nível efetivo {_nivel_efetivo(ch)}")]


def recuperacao(ch: Character, tipo: str) -> list[Change]:
    """Ativa uma Recuperação de Saúde. tipo: 'repouso' (completo, 8h) ou 'semana'.

    Nível 6/5: repouso completo; 4/3: uma semana; 2/1: sem Recuperação natural
    (só com tratamento médico que suba o nível efetivo). Regenera Potência + 1 pontos
    (pág. 67); com tratamento médico: Potência + Resolução (pág. 52 — DÚVIDA: o
    livro cita as duas fórmulas)."""
    if tipo not in ("repouso", "semana"):
        raise RuleError("Tipo de Recuperação inválido.")
    if ch.morto:
        raise RuleError("Personagem morta.")
    if ch.s_perdidos == 0:
        raise RuleError("Saúde já está completa.")
    efs = efeitos_do_personagem(ch.mutacoes)
    eff = _nivel_efetivo(ch)
    permitido = {"repouso": eff >= 5, "semana": eff in (3, 4)}
    if eff == 2 and any(e.kind == "regen_s2" for e in efs):
        permitido["semana"] = True       # mutação Resiliente (Regenerativa)
    if not permitido[tipo]:
        if eff <= 2:
            raise RuleError("Nível 2/1: não se recupera naturalmente; é preciso tratamento médico (pág. 66).")
        esperado = "repouso completo" if eff >= 5 else "uma semana"
        raise RuleError(f"No nível efetivo {eff} o Tempo de Recuperação é {esperado}.")
    pot = ch.aptidao("Potência")
    qtd = pot + ch.aptidao("Resolução") if ch.tratamento_medico else pot + 1
    if any(e.kind == "regen_double" for e in efs):
        qtd *= 2
    antes = _snap(ch)
    ch.s_perdidos = max(0, ch.s_perdidos - qtd)
    if ch.s_perdidos == 0:
        ch.tratamento_medico = 0
    return _diff(antes, ch, {"s": f"regenerou {qtd}"})


def repouso_completo(ch: Character, condicoes_ideais: bool = True) -> list[Change]:
    """Repouso completo em condições ideais: recupera 1 + Resolução d (pág. 60)
    e, se aplicável, ativa a Recuperação de Saúde (níveis 6/5)."""
    out: list[Change] = []
    if condicoes_ideais:
        out += recuperar_d(ch, 1 + ch.aptidao("Resolução"))
        try:
            out += recuperacao(ch, "repouso")
        except RuleError:
            pass
    return out
