"""/criar /ficha /editar /aptidao /caracteristica — fichas de Infectados."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from systems import aptitudes as apt
from systems.caracteristicas import catalogo as cat_car
from systems.characters import GERACOES, novo_personagem, requisitos_atendidos, validar_criacao_completa
from systems.permissions import pode_editar_aptidoes
from systems.resources import RuleError

from .common import (CHOICES_APT, COR, embed_ficha, eh_mestre, personagem_ou_erro, tratar_erro)


class CharacterCog(commands.Cog, name="Fichas"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    # ------------------------------------------------------------------ /criar
    @app_commands.command(name="criar", description="Cria seu(sua) Infectado(a). Depois distribua as Aptidões com /editar.")
    @app_commands.guild_only()
    @app_commands.describe(nome="Nome do(a) Infectado(a)", evento_marcante="Origem passada (uma frase)",
                           ocupacao="Origem atual (uma frase)", geracao="Geração em relação ao Colapso",
                           proposito_pessoal_1="Primeiro Propósito Pessoal", proposito_pessoal_2="Segundo Propósito Pessoal",
                           determinacao_inicial="Só Assimilador: D inicial (padrão 9; E = 10 − D)")
    @app_commands.choices(geracao=[app_commands.Choice(name=g, value=g) for g in GERACOES])
    async def criar(self, inter: discord.Interaction, nome: str, evento_marcante: str, ocupacao: str,
                    geracao: app_commands.Choice[str], proposito_pessoal_1: str, proposito_pessoal_2: str,
                    determinacao_inicial: app_commands.Range[int, 0, 10] = 9):
        if determinacao_inicial != 9 and not eh_mestre(inter):
            raise RuleError("Somente o(a) Assimilador(a) altera o Cabo de Guerra inicial (pág. 81).")
        ch = novo_personagem(inter.guild.id, inter.user.id, nome, D=determinacao_inicial)
        ch.evento_marcante, ch.ocupacao, ch.geracao = evento_marcante.strip(), ocupacao.strip(), geracao.value
        ch.propositos_pessoais = [proposito_pessoal_1.strip(), proposito_pessoal_2.strip()]
        self.bot.db.salvar_personagem(ch)
        self.bot.db.log(inter.guild.id, ch.id, inter.user.id, "criação", f"{ch.nome} D{ch.D}/E{ch.E}")
        e = embed_ficha(ch, inter.user)
        e.set_footer(text="Próximos passos: /editar aptidao (9 pts nos Instintos, 7 em Conhecimentos/Práticas), "
                          "/editar caracteristica, /editar proposito-coletivo e /editar concluir.")
        await inter.response.send_message(f"✅ **{ch.nome}** criado(a)!", embed=e, ephemeral=True)

    # ------------------------------------------------------------------ /ficha
    @app_commands.command(name="ficha", description="Mostra a ficha de um(a) Infectado(a).")
    @app_commands.guild_only()
    @app_commands.describe(jogador="(Assimilador) ver a ficha de outro jogador", publica="Mostrar no canal")
    async def ficha(self, inter: discord.Interaction, jogador: discord.Member | None = None, publica: bool = False):
        if jogador and jogador.id != inter.user.id and not eh_mestre(inter):
            raise RuleError("Somente o(a) Assimilador(a) vê a ficha de outros jogadores.")
        ch = personagem_ou_erro(inter, jogador)
        await inter.response.send_message(embed=embed_ficha(ch, jogador or inter.user), ephemeral=not publica)

    # ------------------------------------------------------------ /aptidao
    @app_commands.command(name="aptidao", description="Lista suas Aptidões e a pilha de dados de cada uma.")
    @app_commands.guild_only()
    async def aptidao(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        linhas = []
        for titulo, lista, dado in (("Instintos", apt.INSTINTOS, "d6"), ("Conhecimentos", apt.CONHECIMENTOS, "d10"),
                                    ("Práticas", apt.PRATICAS, "d10")):
            linhas.append(f"**{titulo}** ({dado} por nível)")
            for n in lista:
                v = ch.aptidao(n)
                linhas.append(f"• {n}: {v}" + (f" → {v}{dado}" if v else " → sem dados"))
        await inter.response.send_message(embed=discord.Embed(title=f"Aptidões de {ch.nome}", color=COR,
                                                              description="\n".join(linhas)), ephemeral=True)

    # ------------------------------------------------------------------ /editar
    editar = app_commands.Group(name="editar", description="Edita sua ficha (campos permitidos)", guild_only=True)

    def _salvar(self, inter, ch, evento, detalhe=""):
        self.bot.db.salvar_personagem(ch)
        self.bot.db.log(inter.guild.id, ch.id, inter.user.id, evento, detalhe)

    @editar.command(name="aptidao", description="Define o valor de uma Aptidão (durante a criação).")
    @app_commands.choices(aptidao=CHOICES_APT)
    async def editar_aptidao(self, inter: discord.Interaction, aptidao: app_commands.Choice[str],
                             valor: app_commands.Range[int, 0, 5], jogador: discord.Member | None = None):
        mestre = eh_mestre(inter)
        if jogador and jogador.id != inter.user.id and not mestre:
            raise RuleError("Somente o(a) Assimilador(a) edita a ficha de outros jogadores.")
        ch = personagem_ou_erro(inter, jogador)
        if not pode_editar_aptidoes(assimilador=mestre, criacao_concluida=ch.criacao_concluida):
            raise RuleError("A criação já foi concluída: Aptidões só mudam por decisão do(a) Assimilador(a).")
        antes = ch.aptidoes.get(aptidao.value, 0)
        apt.validar_valor(aptidao.value, valor)
        ch.aptidoes[aptidao.value] = valor
        self._salvar(inter, ch, "aptidão", f"{aptidao.value}: {antes} → {valor}")
        await inter.response.send_message(f"✅ {aptidao.value}: **{antes}** → **{valor}**", ephemeral=True)

    @editar.command(name="narrativa", description="Edita nome, Origens e Geração.")
    @app_commands.choices(geracao=[app_commands.Choice(name=g, value=g) for g in GERACOES])
    async def editar_narrativa(self, inter: discord.Interaction, nome: str | None = None,
                               evento_marcante: str | None = None, ocupacao: str | None = None,
                               geracao: app_commands.Choice[str] | None = None):
        ch = personagem_ou_erro(inter)
        if nome:
            ch.nome = nome.strip() or ch.nome
        if evento_marcante:
            ch.evento_marcante = evento_marcante.strip()
        if ocupacao:
            ch.ocupacao = ocupacao.strip()
        if geracao:
            ch.geracao = geracao.value
        self._salvar(inter, ch, "narrativa")
        await inter.response.send_message("✅ Ficha atualizada.", embed=embed_ficha(ch, inter.user, False), ephemeral=True)

    @editar.command(name="proposito", description="Substitui um Propósito (ex.: ao cumprir um Pessoal, pág. 79).")
    @app_commands.choices(tipo=[app_commands.Choice(name="Pessoal", value="pessoal"),
                                app_commands.Choice(name="Coletivo", value="coletivo")])
    async def editar_proposito(self, inter: discord.Interaction, tipo: app_commands.Choice[str], texto: str,
                               posicao: app_commands.Range[int, 1, 2] = 1):
        ch = personagem_ou_erro(inter)
        lista = ch.propositos_pessoais if tipo.value == "pessoal" else ch.propositos_coletivos
        while len(lista) < posicao:
            lista.append("")
        lista[posicao - 1] = texto.strip()
        self._salvar(inter, ch, f"propósito {tipo.value}", f"#{posicao}: {texto}")
        await inter.response.send_message("✅ Propósito atualizado.", ephemeral=True)

    @editar.command(name="caracteristica", description="Adiciona ou remove uma Característica de Infectado.")
    @app_commands.choices(acao=[app_commands.Choice(name="adicionar", value="add"),
                                app_commands.Choice(name="remover", value="rem")])
    async def editar_caracteristica(self, inter: discord.Interaction, acao: app_commands.Choice[str], nome: str):
        ch = personagem_ou_erro(inter)
        mestre = eh_mestre(inter)
        if ch.criacao_concluida and not mestre:
            raise RuleError("Após a criação, Características só são concedidas pelo(a) Assimilador(a).")
        cat = cat_car()
        if nome not in cat:
            raise RuleError("Característica não encontrada no livro. Use o autocompletar.")
        aviso = ""
        if acao.value == "add":
            if nome in ch.caracteristicas:
                raise RuleError("Você já possui essa Característica.")
            ok = requisitos_atendidos(ch, cat[nome]["requisitos"])
            if ok is False:
                raise RuleError(f"Requisito não atendido: {cat[nome]['requisitos']}.")
            if ok is None:
                aviso = f"\n⚠️ Requisito não verificado automaticamente: {cat[nome]['requisitos']}."
            ch.caracteristicas.append(nome)
        else:
            if nome not in ch.caracteristicas:
                raise RuleError("Você não possui essa Característica.")
            ch.caracteristicas.remove(nome)
        self._salvar(inter, ch, "característica", f"{acao.value}: {nome}")
        await inter.response.send_message(f"✅ {nome} ({cat[nome]['pontos']} pt) — {acao.name}.{aviso}", ephemeral=True)

    @editar_caracteristica.autocomplete("nome")
    async def _ac_car(self, inter: discord.Interaction, atual: str):
        atual = atual.lower()
        return [app_commands.Choice(name=f"{n} ({c['pontos']} pt)", value=n)
                for n, c in cat_car().items() if atual in n.lower()][:25]

    @editar.command(name="concluir", description="Valida a criação (pontos, limites, Origens) e a conclui.")
    async def editar_concluir(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        erros = validar_criacao_completa(ch, cat_car())
        if erros:
            await inter.response.send_message("⚠️ A ficha ainda não está válida:\n• " + "\n• ".join(erros), ephemeral=True)
            return
        ch.criacao_concluida = True
        self._salvar(inter, ch, "criação concluída")
        await inter.response.send_message("✅ Criação concluída! Boa sorte, Infectado(a).", ephemeral=True)

    @editar.command(name="validar", description="Confere a ficha contra as regras de criação sem concluir.")
    async def editar_validar(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        erros = validar_criacao_completa(ch, cat_car())
        await inter.response.send_message("✅ Tudo certo." if not erros else "⚠️\n• " + "\n• ".join(erros), ephemeral=True)

    # ------------------------------------------------------ /caracteristica ver
    @app_commands.command(name="caracteristica", description="Consulta uma Característica de Infectado do livro.")
    @app_commands.guild_only()
    async def caracteristica(self, inter: discord.Interaction, nome: str):
        c = cat_car().get(nome)
        if not c:
            raise RuleError("Característica não encontrada.")
        e = discord.Embed(title=f"{c['nome']} — {c['pontos']} ponto(s)", description=c["texto"], color=COR)
        e.add_field(name="Requisitos", value=c["requisitos"] or "—")
        if c.get("pagina_livro"):
            e.set_footer(text=f"Livro, pág. {c['pagina_livro']}")
        await inter.response.send_message(embed=e, ephemeral=True)

    @caracteristica.autocomplete("nome")
    async def _ac_car2(self, inter: discord.Interaction, atual: str):
        return await self._ac_car(inter, atual)


async def setup(bot):
    await bot.add_cog(CharacterCog(bot))
