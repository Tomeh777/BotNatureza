"""/mestre — ferramentas do(a) Assimilador(a): administração de fichas e recursos."""
from __future__ import annotations

import random

import discord
from discord import app_commands
from discord.ext import commands

from systems import aptitudes as apt
from systems import assimilation as asm
from systems import resources as res
from systems.caracteristicas import catalogo as cat_car
from systems.dice import parse_notation, roll_pool
from systems.mutations import get_mutation
from systems.resources import RuleError
from systems.rolls import RolagemLivre

from .common import (CHOICES_APT, COR, SomenteAssimilador, embed_ficha, personagem_ou_erro, so_assimilador,
                     texto_mudancas, tratar_erro)
from .dice_commands import RollView, embed_rolagem


class AdminCog(commands.Cog, name="Assimilador"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    mestre = app_commands.Group(name="mestre", description="Ferramentas do(a) Assimilador(a)", guild_only=True)
    config = app_commands.Group(name="config", description="Configuração do servidor", guild_only=True)

    def _aplicar(self, inter, ch, evento, changes, detalhe=""):
        self.bot.db.salvar_personagem(ch)
        self.bot.db.log(inter.guild.id, ch.id, inter.user.id, evento, (detalhe + " " + "; ".join(map(str, changes))).strip())

    async def _resp(self, inter, ch, titulo, changes, extra=""):
        e = discord.Embed(title=f"{titulo} — {ch.nome}", color=COR, description=texto_mudancas(changes) + extra)
        await inter.response.send_message(embed=e)

    # --------------------------------------------------------------- config
    @config.command(name="cargo-assimilador", description="Define o cargo que identifica o(a) Assimilador(a).")
    @so_assimilador()
    async def cargo(self, inter: discord.Interaction, cargo: discord.Role | None = None):
        self.bot.db.definir_cargo_assimilador(inter.guild.id, cargo.id if cargo else None)
        await inter.response.send_message(f"✅ Cargo de Assimilador(a): {cargo.mention if cargo else 'nenhum (apenas quem gerencia o servidor)'}",
                                          ephemeral=True)

    # ------------------------------------------------------------- consulta
    @mestre.command(name="fichas", description="Lista todas as fichas do servidor.")
    @so_assimilador()
    async def fichas(self, inter: discord.Interaction):
        chs = self.bot.db.listar_personagens(inter.guild.id)
        if not chs:
            await inter.response.send_message("Nenhum personagem criado.", ephemeral=True)
            return
        linhas = [f"<@{c.owner_id}> · **{c.nome}** · D{c.D}/E{c.E} · d{c.d} e{c.e} · "
                  f"{'☠️' if c.morto else 'S' + str(c.nivel_saude)} s{c.pontos_saude_nivel}"
                  + (" ⚠️Suscetível" if c.suscetivel else "") + (" 🎲teste" if c.teste_pendente else "") for c in chs]
        await inter.response.send_message(embed=discord.Embed(title="Infectados do grupo", color=COR,
                                                              description="\n".join(linhas)[:4000]), ephemeral=True)

    @mestre.command(name="ficha", description="Mostra a ficha de um jogador.")
    @so_assimilador()
    async def ficha(self, inter: discord.Interaction, jogador: discord.Member):
        ch = personagem_ou_erro(inter, jogador)
        await inter.response.send_message(embed=embed_ficha(ch, jogador), ephemeral=True)

    @mestre.command(name="historico-ficha", description="Histórico de alterações relevantes de uma ficha.")
    @so_assimilador()
    async def hist_ficha(self, inter: discord.Interaction, jogador: discord.Member):
        ch = personagem_ou_erro(inter, jogador)
        linhas = [f"`{r['created_at']}` <@{r['actor_id']}> **{r['evento']}** {r['detalhe'] or ''}"[:300]
                  for r in self.bot.db.historico_ficha(ch.id, 20)]
        await inter.response.send_message(embed=discord.Embed(title=f"Histórico de {ch.nome}", color=COR,
                                                              description="\n".join(linhas) or "—"), ephemeral=True)

    # ------------------------------------------------------------------ saúde
    @mestre.command(name="dano", description="Aplica dano em pontos de Saúde (s).")
    @so_assimilador()
    async def dano(self, inter: discord.Interaction, jogador: discord.Member, pontos: app_commands.Range[int, 1, 200]):
        ch = personagem_ou_erro(inter, jogador)
        ch_changes = res.dano(ch, pontos)
        self._aplicar(inter, ch, "dano", ch_changes, f"{pontos} s")
        await self._resp(inter, ch, f"💥 {pontos} de dano", ch_changes, "\n☠️ **MORTE**" if ch.morto else "")

    @mestre.command(name="curar", description="Cura pontos de Saúde (administrativo).")
    @so_assimilador()
    async def curar(self, inter: discord.Interaction, jogador: discord.Member, pontos: app_commands.Range[int, 1, 200]):
        ch = personagem_ou_erro(inter, jogador)
        c = res.curar_pontos(ch, pontos)
        self._aplicar(inter, ch, "cura", c, f"{pontos} s")
        await self._resp(inter, ch, "💚 Cura", c)

    @mestre.command(name="recuperacao", description="Aplica uma Recuperação de Saúde (repouso diário ou semanal).")
    @app_commands.choices(tipo=[app_commands.Choice(name="Repouso completo (S 6/5)", value="repouso"),
                                app_commands.Choice(name="Repouso semanal (S 4/3)", value="semana")])
    @so_assimilador()
    async def recuperacao(self, inter: discord.Interaction, jogador: discord.Member, tipo: app_commands.Choice[str]):
        ch = personagem_ou_erro(inter, jogador)
        c = res.recuperacao(ch, tipo.value)
        self._aplicar(inter, ch, "recuperação de saúde", c, tipo.value)
        await self._resp(inter, ch, "🛌 Recuperação", c)

    @mestre.command(name="repouso", description="Repouso completo: +1+Resolução d e Recuperação de Saúde (se S 6/5).")
    @so_assimilador()
    async def repouso(self, inter: discord.Interaction, jogador: discord.Member):
        ch = personagem_ou_erro(inter, jogador)
        c = res.repouso_completo(ch)
        self._aplicar(inter, ch, "repouso completo", c)
        await self._resp(inter, ch, "🛌 Repouso completo", c)

    @mestre.command(name="tratamento", description="Registra o teste de Medicina: A mantidos sobem e C mantidos descem o nível efetivo.")
    @so_assimilador()
    async def tratamento(self, inter: discord.Interaction, jogador: discord.Member,
                         a_mantidos: app_commands.Range[int, 0, 20], c_mantidas: app_commands.Range[int, 0, 20] = 0):
        ch = personagem_ou_erro(inter, jogador)
        c = res.aplicar_tratamento_medico(ch, a_mantidos, c_mantidas)
        self._aplicar(inter, ch, "tratamento médico", c)
        await self._resp(inter, ch, "🩺 Tratamento médico", c)

    # ---------------------------------------------------- determinação / E
    @mestre.command(name="perder-d", description="Faz o personagem PERDER pontos de Determinação (d).")
    @so_assimilador()
    async def perder_d(self, inter: discord.Interaction, jogador: discord.Member, pontos: app_commands.Range[int, 1, 20] = 1):
        ch = personagem_ou_erro(inter, jogador)
        c = res.perder_d(ch, pontos)
        self._aplicar(inter, ch, "perda de d", c, str(pontos))
        extra = "\n🎲 **Teste de Assimilação pendente** — use /assimilacao testar." if ch.teste_pendente else ""
        await self._resp(inter, ch, "🧠 Perda de Determinação", c, extra)

    @mestre.command(name="recuperar-d", description="Recupera pontos de Determinação (d).")
    @so_assimilador()
    async def recuperar_d(self, inter: discord.Interaction, jogador: discord.Member, pontos: app_commands.Range[int, 1, 20]):
        ch = personagem_ou_erro(inter, jogador)
        c = res.recuperar_d(ch, pontos)
        self._aplicar(inter, ch, "recuperação de d", c, str(pontos))
        await self._resp(inter, ch, "🧠 Determinação recuperada", c)

    @mestre.command(name="fim-de-cena", description="Fim de cena: recupera todos os pontos e (um jogador ou todos).")
    @so_assimilador()
    async def fim_de_cena(self, inter: discord.Interaction, jogador: discord.Member | None = None):
        chs = [personagem_ou_erro(inter, jogador)] if jogador else self.bot.db.listar_personagens(inter.guild.id)
        linhas = []
        for ch in chs:
            c = res.recuperar_e_fim_de_cena(ch)
            if c:
                self._aplicar(inter, ch, "fim de cena", c)
                linhas.append(f"**{ch.nome}**: " + "; ".join(map(str, c)))
        await inter.response.send_message("🎬 **Fim de cena** — pontos e recuperados.\n" + ("\n".join(linhas) or "Ninguém precisava."))

    @mestre.command(name="clareza", description="Clareza de Propósito: recupera 1 D (Nível) ou neutraliza 1 C.")
    @app_commands.choices(opcao=[app_commands.Choice(name="Restaurar 1 Nível de Determinação", value="nivel"),
                                 app_commands.Choice(name="Neutralizar 1 C de Inoportuna", value="neutralizar_c")])
    @so_assimilador()
    async def clareza(self, inter: discord.Interaction, jogador: discord.Member, opcao: app_commands.Choice[str]):
        ch = personagem_ou_erro(inter, jogador)
        c = res.clareza_de_proposito(ch, opcao.value)
        self._aplicar(inter, ch, "Clareza de Propósito", c, opcao.value)
        await self._resp(inter, ch, "✨ Clareza de Propósito", c)

    @mestre.command(name="cabo-de-guerra", description="Ajusta o Nível de Determinação D (E = 10 − D).")
    @so_assimilador()
    async def cabo(self, inter: discord.Interaction, jogador: discord.Member, D: app_commands.Range[int, 0, 10]):
        ch = personagem_ou_erro(inter, jogador)
        c = res.definir_cabo_de_guerra(ch, D)
        self._aplicar(inter, ch, "cabo de guerra", c, f"D={D}")
        await self._resp(inter, ch, "🪢 Cabo de Guerra", c)

    @mestre.command(name="suscetivel", description="Liga/desliga o Estado Suscetível manualmente (dúvida do livro).")
    @so_assimilador()
    async def suscetivel(self, inter: discord.Interaction, jogador: discord.Member, ativo: bool):
        ch = personagem_ou_erro(inter, jogador)
        antes = ch.suscetivel
        ch.suscetivel = ativo
        self._aplicar(inter, ch, "estado suscetível", [], f"{antes} → {ativo}")
        await inter.response.send_message(f"**{ch.nome}**: Estado Suscetível {antes} → **{ativo}**")

    @mestre.command(name="pedir-teste", description="Marca um Teste de Assimilação pendente (ex.: início de campanha com E > 0).")
    @so_assimilador()
    async def pedir_teste(self, inter: discord.Interaction, jogador: discord.Member):
        ch = personagem_ou_erro(inter, jogador)
        if ch.E < 1:
            raise RuleError("O personagem está com E 0; não há Teste de Assimilação.")
        ch.teste_pendente = True
        self._aplicar(inter, ch, "teste de assimilação marcado", [])
        await inter.response.send_message(f"🎲 {ch.nome}: Teste de Assimilação pendente.")

    # ---------------------------------------------------------- mutações etc
    @mestre.command(name="conceder-mutacao", description="Concede uma mutação (ex.: Assimilação Singular) sem custo.")
    @so_assimilador()
    async def conceder(self, inter: discord.Interaction, jogador: discord.Member, mutacao: str):
        ch = personagem_ou_erro(inter, jogador)
        c = asm.adquirir_mutacao(ch, mutacao, forcar=True)
        self._aplicar(inter, ch, "mutação concedida", c, mutacao)
        await self._resp(inter, ch, f"🧬 {get_mutation(mutacao)['nome']}", c)

    @mestre.command(name="remover-mutacao", description="Remove uma mutação do personagem.")
    @so_assimilador()
    async def remover(self, inter: discord.Interaction, jogador: discord.Member, mutacao: str):
        ch = personagem_ou_erro(inter, jogador)
        c = asm.remover_mutacao(ch, mutacao)
        self._aplicar(inter, ch, "mutação removida", c, mutacao)
        await self._resp(inter, ch, "🧬 Mutação removida", c)

    @conceder.autocomplete("mutacao")
    async def _ac_mut(self, inter: discord.Interaction, atual: str):
        from systems.mutations import buscar
        alvo = atual or "a"
        return [app_commands.Choice(name=f"{m['card']} · {m['nome']}"[:100], value=m["id"]) for m in buscar(alvo)][:25]

    @remover.autocomplete("mutacao")
    async def _ac_mut2(self, inter: discord.Interaction, atual: str):
        jogador = inter.namespace.jogador
        ch = self.bot.db.personagem_do_jogador(inter.guild.id, jogador.id) if jogador else None
        if not ch:
            return []
        return [app_commands.Choice(name=get_mutation(i)["nome"][:100], value=i) for i in ch.mutacoes
                if atual.lower() in get_mutation(i)["nome"].lower()][:25]

    @mestre.command(name="aptidao", description="Define o valor de uma Aptidão de um jogador.")
    @app_commands.choices(aptidao=CHOICES_APT)
    @so_assimilador()
    async def aptidao(self, inter: discord.Interaction, jogador: discord.Member, aptidao: app_commands.Choice[str],
                      valor: app_commands.Range[int, 0, 5]):
        ch = personagem_ou_erro(inter, jogador)
        apt.validar_valor(aptidao.value, valor)
        antes = ch.aptidoes.get(aptidao.value, 0)
        ch.aptidoes[aptidao.value] = valor
        c = [res.Change(aptidao.value, antes, valor)]
        self._aplicar(inter, ch, "aptidão (Assimilador)", c)
        await self._resp(inter, ch, "🎯 Aptidão", c)

    @mestre.command(name="caracteristica", description="Concede ou remove uma Característica, ignorando requisitos.")
    @app_commands.choices(acao=[app_commands.Choice(name="conceder", value="add"), app_commands.Choice(name="remover", value="rem")])
    @so_assimilador()
    async def caracteristica(self, inter: discord.Interaction, jogador: discord.Member,
                             acao: app_commands.Choice[str], nome: str):
        ch = personagem_ou_erro(inter, jogador)
        if nome not in cat_car():
            raise RuleError("Característica não encontrada no livro.")
        if acao.value == "add":
            if nome in ch.caracteristicas:
                raise RuleError("Já possui.")
            ch.caracteristicas.append(nome)
        else:
            if nome not in ch.caracteristicas:
                raise RuleError("Não possui.")
            ch.caracteristicas.remove(nome)
        self._aplicar(inter, ch, "característica (Assimilador)", [], f"{acao.value} {nome}")
        await inter.response.send_message(f"✅ {ch.nome}: {nome} ({acao.name}).")

    @caracteristica.autocomplete("nome")
    async def _ac_car(self, inter: discord.Interaction, atual: str):
        return [app_commands.Choice(name=n, value=n) for n in cat_car() if atual.lower() in n.lower()][:25]

    @mestre.command(name="nova-sessao", description="Nova sessão: Origens voltam a poder ser usadas (1x por sessão).")
    @so_assimilador()
    async def nova_sessao(self, inter: discord.Interaction):
        n = 0
        for ch in self.bot.db.listar_personagens(inter.guild.id):
            ch.origem_usada = {"evento_marcante": False, "ocupacao": False}
            self.bot.db.salvar_personagem(ch)
            n += 1
        await inter.response.send_message(f"🆕 Nova sessão: Origens renovadas para {n} personagem(ns).")

    @mestre.command(name="excluir-personagem", description="Exclui a ficha de um jogador (irreversível).")
    @so_assimilador()
    async def excluir(self, inter: discord.Interaction, jogador: discord.Member, confirmar: bool = False):
        ch = personagem_ou_erro(inter, jogador)
        if not confirmar:
            raise RuleError("Marque confirmar=True para excluir definitivamente.")
        self.bot.db.excluir_personagem(ch.id)
        await inter.response.send_message(f"🗑️ Ficha de {ch.nome} excluída.", ephemeral=True)

    # ------------------------------------------------------ rolagem administrativa
    @mestre.command(name="rolar", description="Rolagem administrativa por notação (oculta, só você vê).")
    @so_assimilador()
    async def rolar(self, inter: discord.Interaction, notacao: str, manter: app_commands.Range[int, 1, 25] = 1,
                    descricao: str = "", publica: bool = False):
        sess = RolagemLivre(roll_pool(parse_notation(notacao)), manter, descricao[:200])
        view = RollView(self.bot, inter.user, sess, inter.channel_id, inter.guild.id, administrativa=not publica)
        await inter.response.send_message(embed=embed_rolagem(sess, inter.user), view=view, ephemeral=not publica)
        view.message = await inter.original_response()


async def setup(bot):
    await bot.add_cog(AdminCog(bot))
