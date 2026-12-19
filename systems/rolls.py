"""Rolagens de Aptidão: montagem da pilha, Roll and Keep e resultado.

REGRAS (Livro, Cap. 1):
- Teste = 1 Instinto (d6 por nível) + opcionalmente 1 Conhecimento/Prática (d10 por nível).
- Base: mantém-se 1 dado. Mantém-se dados adicionais por: Empenho (gasta 1 d, obrigatório
  manter), Rolagem Assimilada (+1), Origem (+1 por Origem, uma vez por sessão, pode ser
  descartado) e por mutações ("mantenha um dado adicional").
- Rolagem Assimilada / Agir por Instinto (pág. 41, glossário pág. 140): gasta 1 e (ou 2 d
  se não houver e) e usa um SEGUNDO Instinto no lugar do Conhecimento/Prática;
  TODOS os dados da rolagem passam a ser d12.
- Os símbolos dos dados mantidos são somados; Penalidade de Saúde remove A do resultado;
  B pode anular C em Ação Simples (não em rolagem assimilada).

ADAPTAÇÃO TÉCNICA: o jogador escolhe os dados mantidos num menu de seleção; o bot só
valida a quantidade. Nada é escolhido automaticamente.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import aptitudes as apt
from .characters import Character
from .conversion import Symbols
from .dice import MAX_DICE, DicePool, Die, roll_pool
from .mutations import Effect, efeitos_do_personagem, efeitos_manuais
from .resources import Change, RuleError, gastar_d, gastar_e, penalidade_de_saude

ORIGENS = {"evento_marcante": "Evento Marcante", "ocupacao": "Ocupação"}


@dataclass
class RollRequest:
    instinto: str
    conhecimento_pratica: str | None = None      # Conhecimento ou Prática
    agir_por_instinto: bool = False              # Rolagem Assimilada
    instinto2: str | None = None                 # segundo Instinto (só Rolagem Assimilada)
    empenho: bool = False
    origens: list[str] = field(default_factory=list)   # "evento_marcante" / "ocupacao"
    acao_em_conflito: bool = False                # False = Ação Simples
    descricao: str = ""


@dataclass
class PoolPlan:
    pool: DicePool
    labels: dict[int, str]
    aptidoes_do_teste: list[str]
    keep_min: int
    keep_max: int
    notas: list[str]
    custos: dict[str, int]         # {"d":n} / {"e":n} a cobrar no início
    origens: list[str]


def _validar_request(req: RollRequest) -> None:
    if apt.CATEGORIA.get(req.instinto) != "instinto":
        raise RuleError(f"'{req.instinto}' não é um Instinto.")
    if req.conhecimento_pratica and apt.CATEGORIA.get(req.conhecimento_pratica) not in ("conhecimento", "pratica"):
        raise RuleError(f"'{req.conhecimento_pratica}' não é Conhecimento nem Prática.")
    if req.agir_por_instinto:
        if not req.instinto2 or apt.CATEGORIA.get(req.instinto2) != "instinto":
            raise RuleError("Rolagem Assimilada exige um segundo Instinto.")
        if req.conhecimento_pratica:
            raise RuleError("Na Rolagem Assimilada o segundo Instinto SUBSTITUI o Conhecimento/Prática.")
    elif req.instinto2:
        raise RuleError("Segundo Instinto só é usado em Rolagem Assimilada (Agir por Instinto).")
    for o in req.origens:
        if o not in ORIGENS:
            raise RuleError(f"Origem inválida: {o}")
    if len(set(req.origens)) != len(req.origens):
        raise RuleError("Cada Origem só pode ser usada uma vez por rolagem.")


def planejar_pilha(ch: Character, req: RollRequest) -> PoolPlan:
    """Monta a pilha de dados e as regras de manutenção (sem rolar, sem gastar)."""
    _validar_request(req)
    efs = efeitos_do_personagem(ch.mutacoes)
    notas: list[str] = []
    spec: dict[int, int] = {}
    labels: dict[int, str] = {}
    aptos = [req.instinto] + ([req.instinto2] if req.agir_por_instinto else
                              ([req.conhecimento_pratica] if req.conhecimento_pratica else []))

    inst_vals = [(req.instinto, ch.aptidao(req.instinto))]
    if req.agir_por_instinto:
        inst_vals.append((req.instinto2, ch.aptidao(req.instinto2)))

    if req.agir_por_instinto:
        # todos os dados da rolagem são d12 (pág. 41)
        spec[12] = sum(v for _, v in inst_vals)
        notas.append("Rolagem Assimilada: todos os dados são d12; B não anula C (pág. 41).")
    else:
        n6 = inst_vals[0][1]
        troca = any(e.kind == "d6_to_d10" and e.aptitude == req.instinto for e in efs)
        if troca:
            spec[10] = spec.get(10, 0) + n6
            notas.append(f"Mutação: d6 de {req.instinto} viram d10.")
        else:
            spec[6] = n6
        if req.conhecimento_pratica:
            n10 = ch.aptidao(req.conhecimento_pratica)
            if n10 > 0:
                spec[10] = spec.get(10, 0) + n10
            else:
                notas.append(f"{req.conhecimento_pratica} 0: apenas o Instinto é rolado.")
        # mutação que troca dados de uma Prática por d12 (ex.: Camuflagem) NÃO é automática
    if spec.get(6) == 0:
        spec.pop(6)
    # --- manutenção
    obrigatorios = 1
    custos: dict[str, int] = {}
    if req.agir_por_instinto:
        obrigatorios += 1
        custos["e"] = 1
    if req.empenho:
        obrigatorios += 1
        custos["d"] = custos.get("d", 0) + 1
        notas.append("Empenho: gasta 1 d; mantém 1 dado adicional (pág. 59; máx. 1x por rodada).")
    extras_mut = [e for e in efs if e.kind == "keep_extra" and e.aptitude in aptos]
    for e in extras_mut:
        obrigatorios += e.amount
        notas.append(f"Mutação {e.source}: mantém 1 dado adicional.")
    for o in req.origens:
        if ch.origem_usada.get(o):
            raise RuleError(f"A Origem '{ORIGENS[o]}' já foi usada nesta sessão.")
    opcionais = len(req.origens)
    if opcionais:
        notas.append("Origem: +1 dado a manter por Origem (pode ser descartado).")
    pool = DicePool(spec)
    total = pool.total()
    if total == 0:
        raise RuleError("A pilha ficou sem dados.")
    if total > MAX_DICE:
        raise RuleError(f"A pilha tem {total} dados; o máximo suportado é {MAX_DICE}.")
    keep_min = min(obrigatorios, total)
    keep_max = min(obrigatorios + opcionais, total)
    return PoolPlan(pool, labels, aptos, keep_min, keep_max, notas, custos, list(req.origens))


def cobrar_custos(ch: Character, plan: PoolPlan, req: RollRequest) -> list[Change]:
    """Valida TODOS os custos antes de cobrar qualquer um; marca Origens usadas.

    Estado Suscetível/Saúde: também cobra o d de agir em S2/S1."""
    pen = penalidade_de_saude(ch)
    d_total = plan.custos.get("d", 0) + pen.custo_d_para_agir
    e_total = plan.custos.get("e", 0)
    if ch.morto:
        raise RuleError("Personagem morta não pode agir.")
    # pré-validação sem alterar o personagem
    from copy import deepcopy
    teste = deepcopy(ch)
    if e_total:
        gastar_e(teste, e_total)
    if d_total:
        gastar_d(teste, d_total)
    changes: list[Change] = []
    if e_total:
        changes += gastar_e(ch, e_total)
    if d_total:
        changes += gastar_d(ch, d_total)
    for o in plan.origens:
        ch.origem_usada[o] = True
    return changes


@dataclass
class Ajuste:
    codigo: str
    rotulo: str
    custo: dict[str, int] = field(default_factory=dict)   # B/d/e
    origem: str = ""


class RollSession:
    """Estado de uma rolagem em andamento (puro; o Discord só o exibe)."""

    def __init__(self, ch: Character, req: RollRequest, plan: PoolPlan, dice: list[Die]):
        self.ch, self.req, self.plan, self.dice = ch, req, plan, dice
        self.kept: list[int] | None = None
        self.aplicados: list[str] = []          # códigos de ajustes aplicados
        self.finalizada = False
        self.efs = efeitos_do_personagem(ch.mutacoes)
        self.pen = penalidade_de_saude(ch)

    # --------------------------------------------------------------- manter
    def manter(self, indices: list[int]) -> None:
        idx = sorted(set(indices))
        if len(idx) != len(indices):
            raise RuleError("Dados repetidos na seleção.")
        validos = {d.index for d in self.dice}
        if any(i not in validos for i in idx):
            raise RuleError("Seleção contém dado inexistente.")
        if not self.plan.keep_min <= len(idx) <= self.plan.keep_max:
            esperado = (str(self.plan.keep_min) if self.plan.keep_min == self.plan.keep_max
                        else f"{self.plan.keep_min} a {self.plan.keep_max}")
            raise RuleError(f"Você deve manter {esperado} dado(s); selecionou {len(idx)}.")
        self.kept = idx

    def dados_mantidos(self) -> list[Die]:
        if self.kept is None:
            raise RuleError("Os dados mantidos ainda não foram escolhidos.")
        return [d for d in self.dice if d.index in self.kept]

    # ------------------------------------------------------------- resultado
    def _efeitos_aplicaveis(self, kind: str) -> list[Effect]:
        return [e for e in self.efs if e.kind == kind and e.aptitude in self.plan.aptidoes_do_teste]

    def resultado(self) -> dict:
        """Calcula o resultado final a partir dos dados mantidos + efeitos + ajustes."""
        base = Symbols()
        for d in self.dados_mantidos():
            base = base + d.symbols
        A, B, C = base.A, base.B, base.C
        log: list[str] = []
        for e in self._efeitos_aplicaveis("add_a"):
            A += 1
            log.append(f"{e.source}: +A")
        for e in self._efeitos_aplicaveis("cancel_c"):
            if C > 0:
                C -= 1
                log.append(f"{e.source}: anula 1 C")
        b_gasto = 0
        penal = self.pen.penalidade_a
        for cod in self.aplicados:
            if cod.startswith("ativar_e:"):
                A += 1
                log.append(f"{cod.split(':', 1)[1]}: +A (gastou 1 e)")
            elif cod.startswith("b_para_a:"):
                B -= 1
                A += 1
                log.append(f"{cod.split(':', 1)[1]}: 1 B → 1 A")
            elif cod == "b_anula_c":
                B -= 1
                C -= 1
                b_gasto += 1
                log.append("1 B anula 1 C (Ação Simples)")
            elif cod == "b_ignora_penalidade":
                B -= self.pen.b_para_ignorar
                penal = 0
                log.append(f"{self.pen.b_para_ignorar} B ignoram a penalidade de Saúde")
            elif cod == "perseverancia":
                penal = 0
                log.append("Perseverança (1 d): ignora a penalidade")
        A_final = max(0, A - penal)
        if penal:
            log.append(f"Penalidade de Saúde: −{min(penal, A)} A")
        res = {"base": base, "A": A_final, "B": B, "C": C, "penalidade_restante": penal,
               "log": log, "bb_s1_ok": None}
        if self.pen.exige_bb_para_sucesso:
            res["bb_s1_ok"] = B >= 2
        return res

    # ---------------------------------------------------------------- ajustes
    def ajustes_disponiveis(self) -> list[Ajuste]:
        if self.kept is None or self.finalizada:
            return []
        r = self.resultado()
        out: list[Ajuste] = []
        if r["B"] >= 1 and r["C"] >= 1 and not self.req.acao_em_conflito and not self.req.agir_por_instinto:
            out.append(Ajuste("b_anula_c", "Gastar 1 B: anular 1 C (Ação Simples)", {"B": 1}))
        if r["penalidade_restante"] and r["B"] >= self.pen.b_para_ignorar and "b_ignora_penalidade" not in self.aplicados:
            out.append(Ajuste("b_ignora_penalidade",
                              f"Gastar {self.pen.b_para_ignorar} B: ignorar penalidade de Saúde",
                              {"B": self.pen.b_para_ignorar}))
        if (r["penalidade_restante"] and self.pen.pode_anular_com_d
                and "perseverancia" not in self.aplicados and not self.ch.suscetivel and self.ch.d >= 1):
            out.append(Ajuste("perseverancia", "Perseverança: gastar 1 d para ignorar a penalidade", {"d": 1}))
        for e in self._efeitos_aplicaveis("b_to_a"):
            cod = f"b_para_a:{e.source}"
            if r["B"] >= 1:
                out.append(Ajuste(cod, f"{e.source}: converter 1 B em 1 A", {"B": 1}, e.source))
        for e in self._efeitos_aplicaveis("add_a_e"):
            cod = f"ativar_e:{e.source}"
            if cod not in self.aplicados and (self.ch.e >= 1 or (not self.ch.suscetivel and self.ch.d >= 2)):
                out.append(Ajuste(cod, f"{e.source}: gastar 1 e para adicionar A", {"e": 1}, e.source))
        return out

    def aplicar(self, codigo: str) -> list[Change]:
        """Aplica um ajuste, validando e cobrando recursos (d/e); B vem do resultado."""
        disp = {a.codigo: a for a in self.ajustes_disponiveis()}
        if codigo not in disp:
            raise RuleError("Esse ajuste não está disponível agora.")
        aj = disp[codigo]
        changes: list[Change] = []
        if aj.custo.get("d"):
            changes += gastar_d(self.ch, aj.custo["d"])
        if aj.custo.get("e"):
            changes += gastar_e(self.ch, aj.custo["e"])
        self.aplicados.append(codigo)
        return changes

    def lembretes_manuais(self) -> list[dict]:
        return efeitos_manuais(self.ch.mutacoes, self.plan.aptidoes_do_teste)


def iniciar_rolagem(ch: Character, req: RollRequest, rng: random.Random | None = None
                    ) -> tuple[RollSession, list[Change]]:
    """Planeja, cobra custos (validando antes) e rola os dados."""
    plan = planejar_pilha(ch, req)
    changes = cobrar_custos(ch, plan, req)
    dice = roll_pool(plan.pool, rng)
    return RollSession(ch, req, plan, dice), changes


# ---------------------------------------------------------------------------
# Rolagem livre (sem ficha): /dados e rolagens administrativas do Assimilador
# ---------------------------------------------------------------------------
class _PlanLivre:
    def __init__(self, keep: int, total: int, notas: list[str]):
        self.keep_min = self.keep_max = keep
        self.aptidoes_do_teste: list[str] = []
        self.notas = notas
        self.origens: list[str] = []
        self.pool = None


class _ReqLivre:
    def __init__(self, descricao: str):
        self.descricao = descricao
        self.agir_por_instinto = False
        self.acao_em_conflito = True    # sem ficha: nenhum ajuste automático


class RolagemLivre:
    """Mesma interface usada pela UI, sem personagem (sem penalidades nem mutações)."""
    ch = None
    kept: list[int] | None
    finalizada = False
    aplicados: list[str] = []

    def __init__(self, dice: list[Die], manter: int, descricao: str = ""):
        if not 1 <= manter <= len(dice):
            raise RuleError(f"Manter deve ficar entre 1 e {len(dice)} (quantidade de dados).")
        self.dice = dice
        self.plan = _PlanLivre(manter, len(dice), [])
        self.req = _ReqLivre(descricao)
        self.kept = None

    def manter(self, indices: list[int]) -> None:
        idx = sorted(set(indices))
        if len(idx) != len(indices) or any(i not in {d.index for d in self.dice} for i in idx):
            raise RuleError("Seleção inválida.")
        if len(idx) != self.plan.keep_min:
            raise RuleError(f"Você deve manter exatamente {self.plan.keep_min} dado(s).")
        self.kept = idx

    def dados_mantidos(self) -> list[Die]:
        if self.kept is None:
            raise RuleError("Os dados mantidos ainda não foram escolhidos.")
        return [d for d in self.dice if d.index in self.kept]

    def resultado(self) -> dict:
        base = Symbols()
        for d in self.dados_mantidos():
            base = base + d.symbols
        return {"base": base, "A": base.A, "B": base.B, "C": base.C, "penalidade_restante": 0,
                "log": [], "bb_s1_ok": None}

    def ajustes_disponiveis(self) -> list[Ajuste]:
        return []

    def lembretes_manuais(self) -> list[dict]:
        return []
