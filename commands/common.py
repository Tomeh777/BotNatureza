"""Utilitários compartilhados pelos comandos (embeds, permissões, formatação)."""
from __future__ import annotations

import discord
from discord import app_commands

from systems import aptitudes as apt
from systems.characters import NIVEIS_SAUDE, Character
from systems.mutations import EMOJI, custo_texto, get_mutation, icones
from systems.permissions import eh_assimilador
from systems.resources import Change, RuleError

COR = 0x7A1F2B          # vermelho-sangue
COR_OK = 0x2B7A4B
COR_ERRO = 0xB3261E

CHOICES_APT = [app_commands.Choice(name=n, value=n) for n in apt.TODAS]
CHOICES_INSTINTO = [app_commands.Choice(name=n, value=n) for n in apt.INSTINTOS]
CHOICES_CP = [app_commands.Choice(name=f"{n} ({'Conhecimento' if apt.CATEGORIA[n] == 'conhecimento' else 'Prática'})",
                                  value=n) for n in apt.CONHECIMENTOS + apt.PRATICAS]


def simbolos(a: int, b: int, c: int) -> str:
    out = EMOJI["A"] * a + EMOJI["B"] * b + EMOJI["C"] * c
    return out or "—"


def simbolos_texto(txt: str) -> str:
    return "".join(EMOJI.get(ch, ch) for ch in txt) or "—"


def eh_mestre(inter: discord.Interaction) -> bool:
    if inter.guild is None or not isinstance(inter.user, discord.Member):
        return False
    m = inter.user
    return eh_assimilador(
        cargo_configurado=inter.client.db.cargo_assimilador(inter.guild.id),
        cargos_do_membro={r.id for r in m.roles},
        gerencia_servidor=m.guild_permissions.manage_guild,
        administrador=m.guild_permissions.administrator,
        dono=inter.guild.owner_id == m.id)


class SomenteAssimilador(app_commands.CheckFailure):
    pass


def so_assimilador():
    """Decorator de checagem para comandos do Assimilador."""
    async def pred(inter: discord.Interaction) -> bool:
        if not eh_mestre(inter):
            raise SomenteAssimilador("Somente o(a) Assimilador(a) pode usar este comando.")
        return True
    return app_commands.check(pred)


async def tratar_erro(inter: discord.Interaction, error: app_commands.AppCommandError) -> None:
    original = getattr(error, "original", error)
    if isinstance(original, (RuleError, ValueError, SomenteAssimilador)):
        msg = f"⚠️ {original}"
    else:
        msg = "❌ Ocorreu um erro inesperado. Tente novamente ou avise o(a) Assimilador(a)."
        import logging
        logging.exception("Erro em comando", exc_info=original)
    if inter.response.is_done():
        await inter.followup.send(msg, ephemeral=True)
    else:
        await inter.response.send_message(msg, ephemeral=True)


def personagem_ou_erro(inter: discord.Interaction, membro: discord.abc.User | None = None) -> Character:
    alvo = membro or inter.user
    ch = inter.client.db.personagem_do_jogador(inter.guild.id, alvo.id)
    if ch is None:
        quem = "Você ainda não tem" if alvo.id == inter.user.id else f"{alvo.display_name} não tem"
        raise RuleError(f"{quem} um(a) Infectado(a). Use /criar.")
    return ch


def barra(atual: int, maximo: int, cheio: str = "●", vazio: str = "○") -> str:
    atual = max(0, min(atual, maximo))
    return cheio * atual + vazio * (maximo - atual)


def texto_mudancas(changes: list[Change]) -> str:
    if not changes:
        return "—"
    return "\n".join(f"`{c.campo}`: **{c.antes}** → **{c.depois}**" + (f" _{c.nota}_" if c.nota else "")
                     for c in changes)


def embed_ficha(ch: Character, dono: discord.abc.User | None = None, completo: bool = True) -> discord.Embed:
    e = discord.Embed(title=f"🧬 {ch.nome}", color=COR)
    if dono:
        e.set_author(name=dono.display_name, icon_url=dono.display_avatar.url)
    S = ch.nivel_saude
    estado = "☠️ Morto" if ch.morto else f"S {S} — {NIVEIS_SAUDE[S]}"
    susc = " · ⚠️ **Estado Suscetível**" if ch.suscetivel else ""
    e.description = (f"**Evento Marcante:** {ch.evento_marcante or '—'}\n**Ocupação:** {ch.ocupacao or '—'}\n"
                     f"**Geração:** {ch.geracao}")
    e.add_field(name="Cabo de Guerra",
                value=(f"**D {ch.D}** · d {ch.d}/{ch.D} {barra(ch.d, ch.D)}\n"
                       f"**E {ch.E}** · e {ch.e}/{ch.E} {barra(ch.e, ch.E)}{susc}"), inline=True)
    e.add_field(name="Saúde",
                value=(f"{estado}\ns {ch.pontos_saude_nivel}/{ch.s_por_nivel} {barra(ch.pontos_saude_nivel, ch.s_por_nivel)}"
                       + (f"\n_Tratamento médico: {ch.tratamento_medico:+d} nível(is) p/ recuperação_" if ch.tratamento_medico else "")),
                inline=True)
    for titulo, lista in (("Instintos (d6)", apt.INSTINTOS), ("Conhecimentos (d10)", apt.CONHECIMENTOS),
                          ("Práticas (d10)", apt.PRATICAS)):
        linhas = []
        for n in lista:
            base, ef = ch.aptidoes.get(n, 0), ch.aptidao(n)
            linhas.append(f"{n}: **{ef}**" + (f" _(base {base})_" if ef != base else ""))
        e.add_field(name=titulo, value="\n".join(linhas), inline=True)
    if completo:
        e.add_field(name="Propósitos",
                    value=("**Pessoais:** " + ("; ".join(ch.propositos_pessoais) or "—") +
                           "\n**Coletivos:** " + ("; ".join(ch.propositos_coletivos) or "—")), inline=False)
        e.add_field(name="Características", value=", ".join(ch.caracteristicas) or "—", inline=False)
        muts = []
        for mid in ch.mutacoes:
            m = get_mutation(mid)
            if m:
                muts.append(f"{m['card']} · **{m['nome']}** ({custo_texto(m['custo'])})")
        e.add_field(name=f"Assimilações ({len(muts)})", value="\n".join(muts)[:1000] or "—", inline=False)
        extra = []
        if ch.c_acumuladas:
            extra.append(f"C acumuladas (Inoportunas): **{ch.c_acumuladas}**/10")
        if ch.teste_pendente:
            extra.append("🎲 **Teste de Assimilação pendente** (/assimilacao testar)")
        if any(ch.pool_assimilacao.values()):
            extra.append("Símbolos a gastar: " + simbolos(*(ch.pool_assimilacao.get(s, 0) for s in "ABC")))
        if ch.perdido_para_assimilacao:
            extra.append("💀 **Perdeu o controle para a Assimilação (10 C)**")
        if not ch.criacao_concluida:
            extra.append("📝 Criação em andamento (/editar concluir)")
        if extra:
            e.add_field(name="Situação", value="\n".join(extra), inline=False)
    return e


def embed_mutacao(m: dict, ch: Character | None = None) -> discord.Embed:
    e = discord.Embed(title=f"{m['nome']}", color=COR,
                      description=icones(m["texto"]))
    e.add_field(name="Card", value=m["card"], inline=True)
    e.add_field(name="Custo", value=simbolos(*(m["custo"].get(s, 0) for s in "ABC")), inline=True)
    if m.get("min_E"):
        e.add_field(name="Requisito", value=f"Nível de Assimilação E {m['min_E']}+", inline=True)
    if m.get("custo_ativacao"):
        e.add_field(name="Ativação", value=", ".join(f"{v} {k}" for k, v in m["custo_ativacao"].items()), inline=True)
    return e
