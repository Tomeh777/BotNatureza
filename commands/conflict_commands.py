"""/conflito — painel de Conflito para o(a) Assimilador(a) (ADAPTAÇÃO TÉCNICA, ver systems/conflicts.py)."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from systems import conflicts as cf
from systems.resources import RuleError

from .common import COR, so_assimilador, tratar_erro


def _linha_obj(i: int, o: dict) -> str:
    alvo = f"/{o['necessario']}" if o["necessario"] else ""
    marca = "✅" if o["cumprido"] else "⬜"
    return f"{i}. {marca} {'🏃 ' if o.get('fuga') else ''}{o['texto']} — A: **{o['progresso']}**{alvo}"


def embed_conflito(c: dict) -> discord.Embed:
    e = discord.Embed(title=f"⚔️ Conflito: {c['nome']}", color=COR, description=f"**Rodada {c['rodada']}**")
    e.add_field(name="Objetivos Principais (qualquer um conclui o Conflito)",
                value="\n".join(_linha_obj(i, o) for i, o in enumerate(c["principais"], 1)), inline=False)
    if c["secundarios"]:
        e.add_field(name="Objetivos Secundários", value="\n".join(
            _linha_obj(i, o) for i, o in enumerate(c["secundarios"], 1)), inline=False)
    if c["ameacas"]:
        e.add_field(name="Ameaças", value="\n".join(
            f"{i}. {'💀' if a['neutralizada'] else '🐺'} {a['nome']} — Ativações: {a['ativacoes']}"
            for i, a in enumerate(c["ameacas"], 1)), inline=False)
    if c["condicionantes"]:
        e.add_field(name="Condicionantes", value="\n".join("• " + x for x in c["condicionantes"]), inline=False)
    if c["notas"]:
        e.add_field(name="Notas", value="\n".join("• " + x for x in c["notas"][-8:])[:1000], inline=False)
    e.set_footer(text="Painel de acompanhamento (livro pág. 198-205). A quantidade de A exigida é definida pelo(a) Assimilador(a).")
    return e


class ConflictCog(commands.Cog, name="Conflito"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    grupo = app_commands.Group(name="conflito", description="Acompanhamento de Conflito (Assimilador)", guild_only=True)

    def _ativo(self, inter):
        r = self.bot.db.conflito_ativo(inter.guild.id, inter.channel_id)
        if not r:
            raise RuleError("Não há Conflito ativo neste canal. Use /conflito iniciar.")
        return r

    async def _mostrar(self, inter, cid, c, msg=""):
        self.bot.db.salvar_conflito(cid, c)
        await inter.response.send_message(msg or None, embed=embed_conflito(c))

    @grupo.command(name="iniciar", description="Inicia um Conflito neste canal.")
    @app_commands.describe(a_exigidos="Quantidade de A exigida para concluir o Objetivo Principal (opcional)",
                           fuga="O Objetivo Principal inicial é uma Fuga")
    @so_assimilador()
    async def iniciar(self, inter: discord.Interaction, nome: str, objetivo_principal: str,
                      a_exigidos: app_commands.Range[int, 1, 99] | None = None, fuga: bool = False):
        if self.bot.db.conflito_ativo(inter.guild.id, inter.channel_id):
            raise RuleError("Já existe um Conflito ativo neste canal. Encerre-o antes (/conflito encerrar).")
        c = cf.novo_conflito(nome, objetivo_principal, a_exigidos, fuga=fuga)
        self.bot.db.criar_conflito(inter.guild.id, inter.channel_id, nome, c)
        await inter.response.send_message(embed=embed_conflito(c))

    @grupo.command(name="ver", description="Mostra o Conflito ativo.")
    async def ver(self, inter: discord.Interaction):
        _, c = self._ativo(inter)
        await inter.response.send_message(embed=embed_conflito(c))

    @grupo.command(name="objetivo", description="Adiciona um Objetivo Principal ou Secundário.")
    @app_commands.choices(tipo=[app_commands.Choice(name="Principal", value="principal"),
                                app_commands.Choice(name="Secundário", value="secundario")])
    @app_commands.describe(a_exigidos="A exigidos para cumprir (opcional)", fuga="É uma Fuga (só Principal)")
    @so_assimilador()
    async def objetivo(self, inter: discord.Interaction, tipo: app_commands.Choice[str], texto: str,
                       a_exigidos: app_commands.Range[int, 1, 99] | None = None, fuga: bool = False):
        cid, c = self._ativo(inter)
        cf.adicionar_objetivo(c, tipo.value, texto, a_exigidos, fuga)
        await self._mostrar(inter, cid, c)

    @grupo.command(name="adicionar", description="Adiciona uma Ameaça, Condicionante ou nota.")
    @app_commands.choices(tipo=[app_commands.Choice(name="Ameaça", value="ameaca"),
                                app_commands.Choice(name="Condicionante", value="condicionante"),
                                app_commands.Choice(name="Nota", value="nota")])
    @so_assimilador()
    async def adicionar(self, inter: discord.Interaction, tipo: app_commands.Choice[str], texto: str):
        cid, c = self._ativo(inter)
        cf.adicionar(c, tipo.value, texto)
        await self._mostrar(inter, cid, c)

    @grupo.command(name="investir", description="Soma (ou corrige com negativo) os A investidos em um objetivo.")
    @app_commands.choices(tipo=[app_commands.Choice(name="Principal", value="principal"),
                                app_commands.Choice(name="Secundário", value="secundario")])
    @so_assimilador()
    async def investir(self, inter: discord.Interaction, tipo: app_commands.Choice[str],
                       numero: app_commands.Range[int, 1, 20], quantidade: int):
        cid, c = self._ativo(inter)
        r = cf.investir(c, tipo.value, numero, quantidade)
        msg = "🏁 **Objetivo Principal cumprido — o Conflito pode ser encerrado.**" if r["encerra_conflito"] else ""
        await self._mostrar(inter, cid, c, msg)

    @grupo.command(name="transferir", description="Adaptar Ação Anterior: cada B transfere 1 A entre objetivos.")
    @app_commands.choices(de_tipo=[app_commands.Choice(name="Principal", value="principal"),
                                   app_commands.Choice(name="Secundário", value="secundario")],
                          para_tipo=[app_commands.Choice(name="Principal", value="principal"),
                                     app_commands.Choice(name="Secundário", value="secundario")])
    @so_assimilador()
    async def transferir(self, inter: discord.Interaction, de_tipo: app_commands.Choice[str],
                         de_numero: app_commands.Range[int, 1, 20], para_tipo: app_commands.Choice[str],
                         para_numero: app_commands.Range[int, 1, 20], quantidade: app_commands.Range[int, 1, 20] = 1):
        cid, c = self._ativo(inter)
        b = cf.transferir(c, (de_tipo.value, de_numero), (para_tipo.value, para_numero), quantidade)
        await self._mostrar(inter, cid, c, f"🔁 {b} A transferido(s) (custa {b} B dos Infectados).")

    @grupo.command(name="cumprir", description="Marca manualmente um objetivo como cumprido (ou não).")
    @app_commands.choices(tipo=[app_commands.Choice(name="Principal", value="principal"),
                                app_commands.Choice(name="Secundário", value="secundario")])
    @so_assimilador()
    async def cumprir(self, inter: discord.Interaction, tipo: app_commands.Choice[str],
                      numero: app_commands.Range[int, 1, 20], cumprido: bool = True):
        cid, c = self._ativo(inter)
        cf.marcar_cumprido(c, tipo.value, numero, cumprido)
        await self._mostrar(inter, cid, c)

    @grupo.command(name="ativacao-de-ameaca", description="Registra uma Ativação de Ameaça.")
    @so_assimilador()
    async def ativacao(self, inter: discord.Interaction, numero: app_commands.Range[int, 1, 20]):
        cid, c = self._ativo(inter)
        cf.ativacao_de_ameaca(c, numero)
        await self._mostrar(inter, cid, c)

    @grupo.command(name="neutralizar", description="Marca uma Ameaça como neutralizada.")
    @so_assimilador()
    async def neutralizar(self, inter: discord.Interaction, numero: app_commands.Range[int, 1, 20], neutralizada: bool = True):
        cid, c = self._ativo(inter)
        cf.neutralizar(c, numero, neutralizada)
        await self._mostrar(inter, cid, c)

    @grupo.command(name="rodada", description="Avança para a próxima rodada.")
    @so_assimilador()
    async def rodada(self, inter: discord.Interaction):
        cid, c = self._ativo(inter)
        n = cf.proxima_rodada(c)
        await self._mostrar(inter, cid, c, f"▶️ **Rodada {n}**")

    @grupo.command(name="encerrar", description="Encerra o Conflito (lembre de usar /mestre fim-de-cena se a cena acabou).")
    @so_assimilador()
    async def encerrar(self, inter: discord.Interaction):
        cid, c = self._ativo(inter)
        self.bot.db.salvar_conflito(cid, c, ativo=False)
        await inter.response.send_message(f"🏁 Conflito **{c['nome']}** encerrado na rodada {c['rodada']}.")


async def setup(bot):
    await bot.add_cog(ConflictCog(bot))
