"""Ficha de Infectado(a) (modelo do Cap. 2, pág. 74-91).

Campos oficiais: Nome, Origens (Evento Marcante e Ocupação), Geração,
Propósitos (2 pessoais + coletivos), Instintos, Conhecimentos, Práticas,
Cabo de Guerra (D/E + d/e), Saúde (S + s), Características, Assimilações
(mutações), C acumuladas. NÃO há XP nem inventário (fora do escopo).

Notação preservada:  D/E/S = NÍVEIS;  d/e/s = PONTOS;  P = Penalidade Padrão.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from . import aptitudes as apt
from .mutations import efeitos_do_personagem, get_mutation

GERACOES = ["pré-Colapso", "Colapso", "pós-Colapso"]
NIVEIS_SAUDE = {6: "Saudável", 5: "Escoriação", 4: "Laceração",
                3: "Ferimentos", 2: "Debilitação", 1: "Incapacitação"}


@dataclass
class Character:
    guild_id: int
    owner_id: int
    nome: str
    id: int | None = None
    evento_marcante: str = ""
    ocupacao: str = ""
    geracao: str = "pós-Colapso"
    propositos_pessoais: list[str] = field(default_factory=list)
    propositos_coletivos: list[str] = field(default_factory=list)
    aptidoes: dict[str, int] = field(default_factory=apt.aptidoes_padrao)
    caracteristicas: list[str] = field(default_factory=list)
    mutacoes: list[str] = field(default_factory=list)          # ids de mutações adquiridas
    # Cabo de Guerra: D + E == 10 sempre (pág. 58)
    D: int = 9
    d: int = 9
    e: int = 1
    suscetivel: bool = False
    # Saúde: total de pontos s perdidos (ver nivel_saude / pontos_saude_atual)
    s_perdidos: int = 0
    tratamento_medico: int = 0       # bônus de nível p/ Tempo de Recuperação (pág. 52)
    # Assimilação
    pool_assimilacao: dict[str, int] = field(default_factory=dict)   # {"A":n,"B":n,"C":n} a gastar
    cartas_sorteadas: list[str] = field(default_factory=list)
    c_neutralizadas: int = 0         # C removidas por Clareza de Propósito (pág. 62)
    teste_pendente: bool = False     # perdeu D e ainda não rolou o Teste de Assimilação
    perdido_para_assimilacao: bool = False
    origem_usada: dict[str, bool] = field(default_factory=lambda: {"evento_marcante": False, "ocupacao": False})
    criacao_concluida: bool = False
    # ---------------------------------------------------------------- derivados
    @property
    def E(self) -> int:
        return 10 - self.D

    # Aptidões ---------------------------------------------------------------
    def bonus_aptidao(self, nome: str) -> int:
        return sum(ef.amount for ef in efeitos_do_personagem(self.mutacoes)
                   if ef.kind == "stat" and ef.aptitude == nome)

    def aptidao(self, nome: str) -> int:
        """Valor efetivo (base + mutações; mutações podem ultrapassar o limite)."""
        return self.aptidoes.get(nome, 0) + self.bonus_aptidao(nome)

    # Saúde ------------------------------------------------------------------
    @property
    def s_por_nivel(self) -> int:
        """1 + Potência + Resolução (pág. 65/82), + bônus de mutação 'Vigoroso'."""
        bonus = sum(1 for ef in efeitos_do_personagem(self.mutacoes) if ef.kind == "s_bonus")
        return 1 + self.aptidao("Potência") + self.aptidao("Resolução") + bonus

    @property
    def s_total(self) -> int:
        return 6 * self.s_por_nivel

    @property
    def morto(self) -> bool:
        return self.s_perdidos >= self.s_total

    @property
    def nivel_saude(self) -> int:
        """S (6..1). Morto => 0."""
        if self.morto:
            return 0
        return 6 - self.s_perdidos // self.s_por_nivel

    @property
    def pontos_saude_nivel(self) -> int:
        """s restantes na barra do S atual."""
        if self.morto:
            return 0
        return self.s_por_nivel - self.s_perdidos % self.s_por_nivel

    # Assimilação ------------------------------------------------------------
    @property
    def c_acumuladas(self) -> int:
        """C acumuladas em Assimilações Inoportunas (pág. 124), já descontadas
        as neutralizadas por Clareza de Propósito (pág. 62)."""
        total = 0
        for mid in self.mutacoes:
            m = get_mutation(mid)
            if m and m["categoria"] == "inoportuna":
                total += m["custo"].get("C", 0)
        return max(0, total - self.c_neutralizadas)

    # Serialização -----------------------------------------------------------
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Character":
        d = dict(d)
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in known})

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, s: str) -> "Character":
        return cls.from_dict(json.loads(s))


def novo_personagem(guild_id: int, owner_id: int, nome: str, *, D: int = 9) -> Character:
    """Cria personagem com os padrões do livro: Determinação 9 / Assimilação 1 (pág. 81).

    O Assimilador pode escolher outro D inicial (soma sempre 10). Se E > 0 o
    Teste de Assimilação inicial deve ser feito (pág. 81) -> teste_pendente.
    """
    if not 0 <= D <= 10:
        raise ValueError("Determinação inicial deve ficar entre 0 e 10.")
    nome = nome.strip()
    if not nome:
        raise ValueError("O personagem precisa de um nome.")
    ch = Character(guild_id=guild_id, owner_id=owner_id, nome=nome, D=D, d=D, e=10 - D)
    ch.teste_pendente = (10 - D) > 0
    return ch


def validar_criacao_completa(ch: Character, caracteristicas_catalogo: dict[str, dict]) -> list[str]:
    """Valida a ficha contra o resumo de criação (pág. 91). Retorna problemas."""
    erros = apt.validar_criacao(ch.aptidoes)
    cp = [n for n in apt.CONHECIMENTOS + apt.PRATICAS]
    total_cp = sum(ch.aptidoes.get(n, 0) for n in cp)
    for n in cp:
        v = ch.aptidoes.get(n, 0)
        if v > 5 or v < 0:
            erros.append(f"{n}: valor inválido.")
    # Custos: até 7 pontos básicos (máx. 2 cada). Acima disso cada ponto custa 2x o nível
    # desejado e consome dos 7 "pontos de experiência" (pág. 83).
    base_cp = 0
    extra_xp = 0
    for n in cp:
        v = ch.aptidoes.get(n, 0)
        base_cp += min(v, apt.CRIACAO_CP_MAX)
        for nivel in range(apt.CRIACAO_CP_MAX + 1, v + 1):
            extra_xp += 2 * nivel
    if base_cp > apt.CRIACAO_CP_TOTAL:
        erros.append(f"Conhecimentos+Práticas usam {base_cp} pontos; limite {apt.CRIACAO_CP_TOTAL} (pág. 80).")
    pts_car = 0
    for nome in ch.caracteristicas:
        c = caracteristicas_catalogo.get(nome)
        if c is None:
            erros.append(f"Característica desconhecida: {nome}")
        else:
            pts_car += c["pontos"]
    if pts_car + extra_xp > apt.CRIACAO_CARACTERISTICAS_PONTOS:
        erros.append(f"Características ({pts_car}) + melhorias extras de Aptidão ({extra_xp}) excedem "
                     f"{apt.CRIACAO_CARACTERISTICAS_PONTOS} pontos de criação (pág. 83).")
    if not ch.evento_marcante.strip():
        erros.append("Falta o Evento Marcante (Origem).")
    if not ch.ocupacao.strip():
        erros.append("Falta a Ocupação (Origem).")
    if len(ch.propositos_pessoais) != 2:
        erros.append("São necessários exatamente 2 Propósitos Pessoais (pág. 79).")
    if ch.D + ch.E != 10:
        erros.append("D + E deve ser 10.")
    return erros


def requisitos_atendidos(ch: Character, texto: str) -> bool | None:
    """Verifica requisitos de Característica no formato do livro (pág. 83+):
    'Potência 2+ e Resolução 2+', 'Geografia ou Sobrevivência 2+', 'Assimilação 2+'.
    True/False = verificado; None = não foi possível interpretar (confirmar manualmente)."""
    import re
    texto = (texto or "").strip()
    if not texto:
        return True
    for clausula in re.split(r"\s+e\s+", texto):
        m = re.fullmatch(r"(.+?)\s+(\d)\+", clausula.strip())
        if not m:
            return None
        nivel = int(m.group(2))
        nomes = [n.strip() for n in re.split(r"\s+ou\s+", m.group(1))]
        ok = False
        for n in nomes:
            if n == "Assimilação":
                ok = ok or ch.E >= nivel
                continue
            canon = apt.normalizar(n)
            if canon is None:
                return None
            ok = ok or ch.aptidao(canon) >= nivel
        if not ok:
            return False
    return True
