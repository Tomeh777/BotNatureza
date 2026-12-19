"""/saude /recursos /recuperacao — consulta e gastos do próprio personagem."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from systems.characters import NIVEIS_SAUDE
from systems.resources import RuleError, gastar_d, gastar_e, penalidade_de_saude

from .common import COR, barra, embed_ficha, personagem_ou_erro, texto_mudancas, tratar_erro

TEMPO = {6: "repouso completo (diário)", 5: "repouso completo (diário)", 4: "repouso semanal",
         3: "repouso semanal", 2: "não se recupera sem tratamento médico", 1: "não se recupera sem tratamento médico"}


class RecoveryCog(commands.Cog, name="Recursos"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    @app_commands.command(name="saude", description="Mostra sua Saúde, penalidades e Tempo de Recuperação.")
    @app_commands.guild_only()
    async def saude(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        if ch.morto:
            await inter.response.send_message(f"☠️ **{ch.nome}** está morto(a).", ephemeral=True)
            return
        p = penalidade_de_saude(ch)
        e = discord.Embed(title=f"❤️ Saúde de {ch.nome}", color=COR)
        e.add_field(name="Nível", value=f"**S {p.nivel}** — {NIVEIS_SAUDE[p.nivel]}", inline=True)
        e.add_field(name="Pontos (s) neste nível",
                    value=f"{ch.pontos_saude_nivel}/{ch.s_por_nivel} {barra(ch.pontos_saude_nivel, ch.s_por_nivel)}", inline=True)
        e.add_field(name="Penalidade", value=(f"−{p.penalidade_a} A em todos os testes" if p.penalidade_a else "nenhuma")
                    + (f"\nAgir custa {p.custo_d_para_agir} d" if p.custo_d_para_agir else "")
                    + (f"\nIgnorar com {p.b_para_ignorar} B" if p.penalidade_a else "")
                    + (f"\n{p.aviso}" if p.aviso else ""), inline=False)
        eff = max(1, min(6, p.nivel + ch.tratamento_medico))
        e.add_field(name="Tempo de Recuperação", value=TEMPO[eff] + (" (com tratamento médico)" if ch.tratamento_medico else ""),
                    inline=False)
        e.set_footer(text="Total: cada um dos 6 níveis tem 1 + Potência + Resolução pontos (pág. 65).")
        await inter.response.send_message(embed=e, ephemeral=True)

    recursos = app_commands.Group(name="recursos", description="Determinação e Assimilação", guild_only=True)

    @recursos.command(name="ver", description="Mostra Cabo de Guerra, Saúde e estados.")
    async def ver(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        await inter.response.send_message(embed=embed_ficha(ch, inter.user, completo=False), ephemeral=True)

    @recursos.command(name="gastar", description="Gasta Pontos de Determinação (d) ou de Assimilação (e).")
    @app_commands.choices(tipo=[app_commands.Choice(name="Determinação (d)", value="d"),
                                app_commands.Choice(name="Assimilação (e) — sem e, paga 2 d por e", value="e")])
    async def gastar(self, inter: discord.Interaction, tipo: app_commands.Choice[str],
                     quantidade: app_commands.Range[int, 1, 20] = 1, motivo: str = ""):
        ch = personagem_ou_erro(inter)
        changes = (gastar_d if tipo.value == "d" else gastar_e)(ch, quantidade)
        self.bot.db.salvar_personagem(ch)
        self.bot.db.log(inter.guild.id, ch.id, inter.user.id, f"gasto de {tipo.value}", f"{quantidade} {motivo}".strip())
        aviso = "\n⚠️ **Estado Suscetível**: você não pode mais gastar d até concluir a Assimilação." if ch.suscetivel else ""
        await inter.response.send_message(f"**{ch.nome}** gastou {quantidade} {tipo.value}"
                                          + (f" ({motivo})" if motivo else "") + f"\n{texto_mudancas(changes)}{aviso}")

    @app_commands.command(name="recuperacao", description="Explica as regras de Recuperação (o(a) Assimilador(a) as aplica).")
    @app_commands.guild_only()
    async def recuperacao(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        pot, res = ch.aptidao("Potência"), ch.aptidao("Resolução")
        e = discord.Embed(title="Recuperação", color=COR, description=(
            "**Saúde** — o Tempo de Recuperação depende do Nível de Saúde:\n"
            "• S 6 e 5: repouso completo (diário)\n• S 4 e 3: repouso semanal\n"
            "• S 2 e 1: só com tratamento médico (teste de Medicina)\n"
            f"Cada Recuperação regenera **Potência + 1 = {pot + 1}** pontos s (você).\n\n"
            f"**Determinação** — repouso completo em condições ideais: **1 + Resolução = {1 + res}** pontos d.\n"
            "**Assimilação** — os pontos e voltam ao máximo ao fim de cada cena.\n\n"
            "Quem aplica a Recuperação é o(a) Assimilador(a) (comando /mestre)."))
        await inter.response.send_message(embed=e, ephemeral=True)


async def setup(bot):
    await bot.add_cog(RecoveryCog(bot))
