"""/rolar /dados /historico /resultado — sistema de dados (Roll and Keep)."""
from __future__ import annotations

import random

import discord
from discord import app_commands
from discord.ext import commands

import config
from systems.dice import parse_notation, roll_pool
from systems.mutations import icones
from systems.resources import RuleError
from systems.rolls import RollRequest, RolagemLivre, iniciar_rolagem

from .common import (CHOICES_CP, CHOICES_INSTINTO, COR, COR_OK, eh_mestre, personagem_ou_erro, simbolos,
                     simbolos_texto, texto_mudancas, tratar_erro)


def dados_para_db(sess) -> list[dict]:
    return [{"i": d.index, "lados": d.sides, "face": d.face, "simbolos": d.text} for d in sess.dice]


def linhas_dados(sess) -> str:
    linhas = []
    for d in sess.dice:
        marca = "✅" if (sess.kept and d.index in sess.kept) else "▫️"
        linhas.append(f"{marca} `#{d.index:>2}` d{d.sides:<2} → **{d.face}** · {simbolos_texto(d.text)}")
    return "\n".join(linhas)


def embed_rolagem(sess, usuario: discord.abc.User, changes=None, finalizada: bool = False,
                  expirada: bool = False) -> discord.Embed:
    ch = sess.ch
    titulo = "🎲 Rolagem" + (" — resultado final" if finalizada else "")
    e = discord.Embed(title=titulo, color=COR_OK if finalizada else COR)
    e.set_author(name=usuario.display_name, icon_url=usuario.display_avatar.url)
    apts = " + ".join(sess.plan.aptidoes_do_teste) or "livre"
    tipo = ""
    if ch is not None and sess.req.agir_por_instinto:
        tipo = " · **Rolagem Assimilada**"
    e.add_field(name="Quem / Personagem", value=f"{usuario.mention} · {ch.nome if ch else '—'}", inline=True)
    e.add_field(name="Aptidão", value=apts + tipo + (f"\n_{sess.req.descricao}_" if sess.req.descricao else ""), inline=True)
    e.add_field(name="Dados rolados", value=linhas_dados(sess)[:1020], inline=False)
    k = sess.plan
    manter = str(k.keep_min) if k.keep_min == k.keep_max else f"{k.keep_min} a {k.keep_max}"
    if sess.kept is None:
        e.add_field(name="Escolha os dados a manter",
                    value=f"Selecione **{manter}** dado(s) no menu abaixo e confirme.", inline=False)
    else:
        r = sess.resultado()
        e.add_field(name="Resultado", value=(f"{simbolos(r['A'], r['B'], r['C'])}\n"
                                             f"**A** {r['A']} · **B** {r['B']} · **C** {r['C']}"), inline=False)
        if r["log"]:
            e.add_field(name="Efeitos aplicados", value="\n".join("• " + x for x in r["log"])[:1000], inline=False)
        if getattr(sess, "pen", None) and sess.pen.aviso:
            e.add_field(name="⚠️ Saúde", value=sess.pen.aviso, inline=False)
        if r.get("bb_s1_ok") is False and not finalizada:
            e.add_field(name="⚠️ Nível 1", value="Ação com teste só funciona se sobrarem BB (🦌🦌).", inline=False)
        if not finalizada and sess.ajustes_disponiveis():
            e.add_field(name="Ajustes possíveis", value="Use o menu para gastar B/d/e conforme as regras.", inline=False)
    if k.notas:
        e.add_field(name="Regras desta rolagem", value="\n".join("• " + n for n in k.notas)[:1000], inline=False)
    if changes:
        e.add_field(name="Recursos gastos", value=texto_mudancas(changes)[:1000], inline=False)
    if sess.kept is not None:
        lembr = sess.lembretes_manuais()
        if lembr:
            e.add_field(name="📌 Assimilações que podem se aplicar (manual)",
                        value="\n".join(f"**{m['nome']}** — {icones(m['texto'])[:180]}" for m in lembr[:4])[:1000],
                        inline=False)
    if expirada:
        e.set_footer(text="⌛ Interação expirada sem finalizar (rolagem não registrada no histórico).")
    return e


class RollView(discord.ui.View):
    def __init__(self, bot, usuario, sess, canal_id, guild_id, *, administrativa=False, changes=None):
        super().__init__(timeout=config.ROLL_TIMEOUT_SECONDS)
        self.bot, self.usuario, self.sess = bot, usuario, sess
        self.canal_id, self.guild_id, self.administrativa = canal_id, guild_id, administrativa
        self.changes = list(changes or [])
        self.selecao: list[int] = []
        self.message: discord.Message | None = None
        self._montar_manter()

    # --- construção dos componentes
    def _montar_manter(self):
        self.clear_items()
        k = self.sess.plan
        opts = [discord.SelectOption(label=f"#{d.index} · d{d.sides} → {d.face} · {d.text or '—'}",
                                     value=str(d.index)) for d in self.sess.dice]
        sel = discord.ui.Select(placeholder="Escolha os dados a manter", options=opts,
                                min_values=k.keep_min, max_values=k.keep_max)
        sel.callback = self._on_select
        self.add_item(sel)
        btn = discord.ui.Button(label="Confirmar dados mantidos", style=discord.ButtonStyle.success, emoji="✅")
        btn.callback = self._on_confirm
        self.add_item(btn)

    def _montar_ajustes(self):
        self.clear_items()
        ajustes = self.sess.ajustes_disponiveis()
        if ajustes:
            sel = discord.ui.Select(placeholder="Ajustes (gastar B / d / e)",
                                    options=[discord.SelectOption(label=a.rotulo[:100], value=a.codigo[:100])
                                             for a in ajustes[:25]])
            sel.callback = self._on_ajuste
            self.add_item(sel)
        fin = discord.ui.Button(label="Finalizar rolagem", style=discord.ButtonStyle.primary, emoji="🏁")
        fin.callback = self._on_finalizar
        self.add_item(fin)

    # --- permissões
    async def interaction_check(self, inter: discord.Interaction) -> bool:
        if inter.user.id == self.usuario.id or eh_mestre(inter):
            return True
        await inter.response.send_message("Somente quem rolou (ou o(a) Assimilador(a)) pode mexer nesta rolagem.",
                                          ephemeral=True)
        return False

    # --- callbacks
    async def _on_select(self, inter: discord.Interaction):
        self.selecao = [int(v) for v in inter.data.get("values", [])]
        await inter.response.defer()

    async def _on_confirm(self, inter: discord.Interaction):
        try:
            self.sess.manter(self.selecao)
        except RuleError as e:
            await inter.response.send_message(f"⚠️ {e}", ephemeral=True)
            return
        self._montar_ajustes()
        await inter.response.edit_message(embed=embed_rolagem(self.sess, self.usuario, self.changes), view=self)

    async def _on_ajuste(self, inter: discord.Interaction):
        codigo = inter.data["values"][0]
        try:
            novos = self.sess.aplicar(codigo)
        except RuleError as e:
            await inter.response.send_message(f"⚠️ {e}", ephemeral=True)
            return
        self.changes += novos
        if self.sess.ch is not None:
            self.bot.db.salvar_personagem(self.sess.ch)
            self.bot.db.log(self.guild_id, self.sess.ch.id, inter.user.id, "ajuste de rolagem",
                            codigo + " " + "; ".join(str(c) for c in novos))
        self._montar_ajustes()
        await inter.response.edit_message(embed=embed_rolagem(self.sess, self.usuario, self.changes), view=self)

    async def _on_finalizar(self, inter: discord.Interaction):
        self.sess.finalizada = True
        r = self.sess.resultado()
        self.bot.db.registrar_rolagem(
            guild_id=self.guild_id, channel_id=self.canal_id, user_id=self.usuario.id, ch=self.sess.ch,
            aptidoes=self.sess.plan.aptidoes_do_teste, descricao=self.sess.req.descricao,
            dados=dados_para_db(self.sess), mantidos=self.sess.kept or [],
            resultado={"A": r["A"], "B": r["B"], "C": r["C"], "log": r["log"],
                       "recursos": [str(c) for c in self.changes]},
            administrativa=self.administrativa)
        self.clear_items()
        self.stop()
        await inter.response.edit_message(embed=embed_rolagem(self.sess, self.usuario, self.changes, finalizada=True),
                                          view=None)

    async def on_timeout(self):
        if self.message and not self.sess.finalizada:
            try:
                await self.message.edit(embed=embed_rolagem(self.sess, self.usuario, self.changes, expirada=True),
                                        view=None)
            except discord.HTTPException:
                pass


class DiceCog(commands.Cog, name="Dados"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    @app_commands.command(name="rolar", description="Rola uma Aptidão: Instinto (d6) + Conhecimento/Prática (d10).")
    @app_commands.guild_only()
    @app_commands.describe(
        instinto="Instinto do teste (d6)", conhecimento_pratica="Conhecimento ou Prática (d10), opcional",
        agir_por_instinto="Rolagem Assimilada: gasta 1 e (ou 2 d), usa 2º Instinto e todos os dados viram d12",
        segundo_instinto="2º Instinto (só na Rolagem Assimilada)",
        empenho="Gasta 1 d para manter 1 dado adicional", usar_origem="Origem que adiciona 1 dado a manter (1x/sessão)",
        conflito="É uma Ação em Conflito? (padrão: Ação Simples)", descricao="Do que se trata o teste")
    @app_commands.choices(instinto=CHOICES_INSTINTO, conhecimento_pratica=CHOICES_CP, segundo_instinto=CHOICES_INSTINTO,
                          usar_origem=[app_commands.Choice(name="Evento Marcante", value="evento_marcante"),
                                       app_commands.Choice(name="Ocupação", value="ocupacao"),
                                       app_commands.Choice(name="Ambas", value="ambas")])
    async def rolar(self, inter: discord.Interaction, instinto: app_commands.Choice[str],
                    conhecimento_pratica: app_commands.Choice[str] | None = None, agir_por_instinto: bool = False,
                    segundo_instinto: app_commands.Choice[str] | None = None, empenho: bool = False,
                    usar_origem: app_commands.Choice[str] | None = None, conflito: bool = False,
                    descricao: str = ""):
        ch = personagem_ou_erro(inter)
        origens = []
        if usar_origem:
            origens = ["evento_marcante", "ocupacao"] if usar_origem.value == "ambas" else [usar_origem.value]
        req = RollRequest(instinto=instinto.value,
                          conhecimento_pratica=conhecimento_pratica.value if conhecimento_pratica else None,
                          agir_por_instinto=agir_por_instinto,
                          instinto2=segundo_instinto.value if segundo_instinto else None,
                          empenho=empenho, origens=origens, acao_em_conflito=conflito, descricao=descricao[:200])
        sess, changes = iniciar_rolagem(ch, req)
        self.bot.db.salvar_personagem(ch)
        if changes:
            self.bot.db.log(inter.guild.id, ch.id, inter.user.id, "custos de rolagem", "; ".join(map(str, changes)))
        view = RollView(self.bot, inter.user, sess, inter.channel_id, inter.guild.id, changes=changes)
        await inter.response.send_message(embed=embed_rolagem(sess, inter.user, changes), view=view)
        view.message = await inter.original_response()

    @app_commands.command(name="dados", description="Rolagem livre por notação (ex.: 36 21 22 ou 3d6 2d10 2d12).")
    @app_commands.guild_only()
    @app_commands.describe(notacao="Ícones do livro (6=d6, 1=d10, 2=d12): '36 21 22' = 3d6 2d10 2d12",
                           manter="Quantos dados manter (padrão 1)", descricao="Descrição opcional")
    async def dados(self, inter: discord.Interaction, notacao: str, manter: app_commands.Range[int, 1, 25] = 1,
                    descricao: str = ""):
        pool = parse_notation(notacao)
        sess = RolagemLivre(roll_pool(pool), manter, descricao[:200])
        view = RollView(self.bot, inter.user, sess, inter.channel_id, inter.guild.id)
        await inter.response.send_message(embed=embed_rolagem(sess, inter.user), view=view)
        view.message = await inter.original_response()

    @app_commands.command(name="historico", description="Últimas rolagens (suas, ou de todos se você for Assimilador).")
    @app_commands.guild_only()
    async def historico(self, inter: discord.Interaction, jogador: discord.Member | None = None,
                        quantidade: app_commands.Range[int, 1, 25] = 10):
        mestre = eh_mestre(inter)
        alvo = jogador.id if jogador else (None if mestre else inter.user.id)
        if jogador and jogador.id != inter.user.id and not mestre:
            raise RuleError("Somente o(a) Assimilador(a) vê o histórico de outros jogadores.")
        rows = self.bot.db.historico_rolagens(inter.guild.id, user_id=alvo, limite=quantidade,
                                              incluir_administrativas=mestre)
        if not rows:
            await inter.response.send_message("Nenhuma rolagem registrada.", ephemeral=True)
            return
        linhas = []
        for r in rows:
            import json as _j
            res = _j.loads(r["resultado"])
            linhas.append(f"`#{r['id']}` <@{r['user_id']}> · {r['character_nome'] or 'sem ficha'} · "
                          f"{r['aptidoes'] or 'livre'} → {simbolos(res.get('A', 0), res.get('B', 0), res.get('C', 0))}"
                          + (" 🔒" if r["administrativa"] else ""))
        await inter.response.send_message(embed=discord.Embed(title="📜 Histórico de rolagens", color=COR,
                                                              description="\n".join(linhas)), ephemeral=True)

    @app_commands.command(name="resultado", description="Mostra os detalhes de uma rolagem anterior pelo número.")
    @app_commands.guild_only()
    async def resultado(self, inter: discord.Interaction, numero: int):
        r = self.bot.db.rolagem(numero, inter.guild.id)
        if not r or (r["administrativa"] and not eh_mestre(inter)):
            raise RuleError("Rolagem não encontrada.")
        import json as _j
        dados, mant, res = _j.loads(r["dados"]), _j.loads(r["mantidos"]), _j.loads(r["resultado"])
        linhas = "\n".join(f"{'✅' if d['i'] in mant else '▫️'} `#{d['i']:>2}` d{d['lados']} → **{d['face']}** · "
                           f"{simbolos_texto(d['simbolos'])}" for d in dados)
        e = discord.Embed(title=f"🎲 Rolagem #{r['id']}", color=COR, description=linhas[:3800])
        e.add_field(name="Quem", value=f"<@{r['user_id']}> · {r['character_nome'] or '—'}")
        e.add_field(name="Aptidão", value=r["aptidoes"] or "livre")
        e.add_field(name="Resultado final", value=simbolos(res.get("A", 0), res.get("B", 0), res.get("C", 0)), inline=False)
        if res.get("log"):
            e.add_field(name="Efeitos", value="\n".join("• " + x for x in res["log"])[:1000], inline=False)
        if res.get("recursos"):
            e.add_field(name="Recursos", value="\n".join(res["recursos"])[:1000], inline=False)
        e.set_footer(text=str(r["created_at"]))
        await inter.response.send_message(embed=e, ephemeral=True)


async def setup(bot):
    await bot.add_cog(DiceCog(bot))
