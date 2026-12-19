"""/ajuda e /regras — consulta às regras cadastradas (resumos das mecânicas oficiais)."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from systems.conversion import full_table

from .common import COR, eh_mestre, tratar_erro
from .regras_texto import TOPICOS


class HelpCog(commands.Cog, name="Ajuda"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    @app_commands.command(name="ajuda", description="Como usar o bot.")
    async def ajuda(self, inter: discord.Interaction):
        e = discord.Embed(title="🧬 Assimilação RPG — ajuda", color=COR)
        e.add_field(name="Começando", value="`/criar` → `/editar aptidao` (9 pts Instintos, 7 Conhecimentos/Práticas) → "
                    "`/editar caracteristica` → `/editar concluir`. Veja tudo com `/ficha`.", inline=False)
        e.add_field(name="Jogando", value="`/rolar` (escolha os dados a manter no menu) · `/dados` (notação livre) · "
                    "`/historico` · `/resultado` · `/saude` · `/recursos gastar` · `/assimilacao ...`", inline=False)
        e.add_field(name="Regras", value="`/regras` mostra resumos oficiais com a página do livro.", inline=False)
        if eh_mestre(inter):
            e.add_field(name="Assimilador(a)", value="`/mestre ...` (dano, cura, recuperações, perda de d, clareza, mutações, "
                        "nova-sessão, rolagem oculta) · `/conflito ...` · `/config cargo-assimilador`", inline=False)
        await inter.response.send_message(embed=e, ephemeral=True)

    @app_commands.command(name="regras", description="Consulta um resumo das regras oficiais (com página do livro).")
    @app_commands.choices(topico=[app_commands.Choice(name=v["titulo"], value=k) for k, v in TOPICOS.items()])
    async def regras(self, inter: discord.Interaction, topico: app_commands.Choice[str]):
        t = TOPICOS[topico.value]
        e = discord.Embed(title=t["titulo"], description=t["texto"], color=COR)
        if topico.value == "conversao":
            tab = full_table()
            linhas = ["`Face  d6    d10   d12`"] + [
                f"`{f:>4}  {tab[6].get(f, '·') or '—':<5} {tab[10].get(f, '·') or '—':<5} {tab[12].get(f, '·') or '—':<5}`"
                for f in range(1, 13)]
            e.add_field(name="Tabela (pág. 43)", value="\n".join(linhas))
        e.set_footer(text="Resumo. Livro: " + t["paginas"])
        await inter.response.send_message(embed=e, ephemeral=True)


async def setup(bot):
    await bot.add_cog(HelpCog(bot))
