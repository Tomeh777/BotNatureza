"""/assimilacao — Teste de Assimilação, cartas, mutações e consulta ao catálogo (Cap. 4)."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from systems import assimilation as asm
from systems.mutations import (CATEGORIAS, EMOJI, LIMITE_C, buscar, cards_da_categoria, catalogo, custo_texto,
                               get_card, get_mutation, icones)
from systems.resources import RuleError, concluir_assimilacao

from .common import (COR, COR_OK, eh_mestre, embed_mutacao, personagem_ou_erro, simbolos, simbolos_texto,
                     texto_mudancas, tratar_erro)

NOME_CAT = {"evolutiva": "Evolutivas ♥", "adaptativa": "Adaptativas ♦", "inoportuna": "Inoportunas ♠", "singular": "Singulares ♣"}


def embeds_card(card: dict) -> list[discord.Embed]:
    """Um card pode estourar o limite de embed: divide em vários."""
    embeds, atual, tam = [], None, 0

    def novo(cont=False):
        t = card["nome"] + (" (cont.)" if cont else "")
        e = discord.Embed(title=t, color=COR, description=None if cont else card["descricao"][:1500])
        return e, len(t) + (0 if cont else len(card["descricao"][:1500]))
    atual, tam = novo()
    for m in card["mutacoes"]:
        titulo = f"{simbolos(*(m['custo'].get(s, 0) for s in 'ABC'))} {m['nome']}" + (f" · E {m['min_E']}+" if m["min_E"] else "")
        corpo = icones(m["texto"])[:1000]
        if tam + len(titulo) + len(corpo) > 5200 or len(atual.fields) >= 24:
            embeds.append(atual)
            atual, tam = novo(True)
        atual.add_field(name=titulo[:250], value=corpo or "—", inline=False)
        tam += len(titulo) + len(corpo)
    if card.get("pagina_livro"):
        atual.set_footer(text=f"{NOME_CAT[card['categoria']]} · {card['nome']} · Livro, pág. {card['pagina_livro']}")
    embeds.append(atual)
    return embeds


class AssimilationCog(commands.Cog, name="Assimilação"):
    def __init__(self, bot):
        self.bot = bot

    async def cog_app_command_error(self, inter, error):
        await tratar_erro(inter, error)

    grupo = app_commands.Group(name="assimilacao", description="Processo de Assimilação e mutações", guild_only=True)

    def _salvar(self, inter, ch, evento, detalhe=""):
        self.bot.db.salvar_personagem(ch)
        self.bot.db.log(inter.guild.id, ch.id, inter.user.id, evento, detalhe)

    # ----------------------------------------------------------- teste
    @grupo.command(name="testar", description="Rola seu Teste de Assimilação pendente (1d10 + 1d12 por nível E).")
    async def testar(self, inter: discord.Interaction, jogador: discord.Member | None = None):
        if jogador and jogador.id != inter.user.id and not eh_mestre(inter):
            raise RuleError("Somente o(a) Assimilador(a) rola o teste de outro jogador.")
        ch = personagem_ou_erro(inter, jogador)
        dados = asm.rolar_teste_assimilacao(ch)
        r = asm.aplicar_teste_assimilacao(ch, dados)     # todos os dados contam (pág. 124)
        self._salvar(inter, ch, "Teste de Assimilação",
                     f"E{ch.E}: {r['simbolos']} · C acumuladas antes: {r['c_acumuladas_antes']}")
        sim = r["simbolos"]
        linhas = "\n".join(f"`d{d.sides}` → **{d.face}** · {simbolos_texto(d.text)}" for d in dados)
        e = discord.Embed(title=f"🧬 Teste de Assimilação — {ch.nome}", color=COR, description=linhas)
        e.add_field(name="Símbolos obtidos (todos contam)", value=simbolos(sim.A, sim.B, sim.C), inline=False)
        e.add_field(name="Cartas a sortear",
                    value=f"{EMOJI['A']} {sim.A} Evolutiva(s) · {EMOJI['B']} {sim.B} Adaptativa(s) · "
                          f"{EMOJI['C']} {sim.C} Inoportuna(s)", inline=False)
        e.add_field(name="Limite de Pressão", value=f"C acumuladas {r['c_acumuladas_antes']} + {sim.C} do teste = "
                    f"**{r['c_acumuladas_antes'] + sim.C}**/{LIMITE_C}", inline=False)
        if r["perdeu_controle"]:
            e.add_field(name="💀 PERDA DE CONTROLE",
                        value="Atingiu 10 C: o(a) Infectado(a) perde o controle da personagem (pág. 124).", inline=False)
        e.set_footer(text="No próximo momento calmo/repouso: /assimilacao sortear e /assimilacao comprar.")
        await inter.response.send_message(embed=e)

    @grupo.command(name="sortear", description="Sorteia as cartas do seu Teste de Assimilação (momento calmo/repouso).")
    async def sortear(self, inter: discord.Interaction, jogador: discord.Member | None = None):
        if jogador and jogador.id != inter.user.id and not eh_mestre(inter):
            raise RuleError("Somente o(a) Assimilador(a) sorteia para outro jogador.")
        ch = personagem_ou_erro(inter, jogador)
        cartas = asm.sortear_para_personagem(ch)
        self._salvar(inter, ch, "sorteio de cartas", ", ".join(cartas))
        linhas = [f"• {NOME_CAT[get_card(c)['categoria']]} — **{get_card(c)['nome']}**" for c in cartas]
        await inter.response.send_message(
            embed=discord.Embed(title=f"🃏 Cartas de {ch.nome}", color=COR,
                                description="\n".join(linhas) + "\n\nUse **/assimilacao cartas** para ver as mutações e "
                                                                "**/assimilacao comprar** para gastar seus símbolos."))

    @grupo.command(name="cartas", description="Mostra as cartas sorteadas, seus símbolos a gastar e o que dá para comprar.")
    async def cartas(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        if not ch.cartas_sorteadas:
            raise RuleError("Você não tem cartas sorteadas. Use /assimilacao testar e /assimilacao sortear.")
        embeds = [discord.Embed(title="Símbolos a gastar", color=COR_OK,
                                description=simbolos(*(ch.pool_assimilacao.get(s, 0) for s in "ABC")) +
                                            f"\nNível de Assimilação atual: **E {ch.E}**")]
        for cid in ch.cartas_sorteadas:
            embeds += embeds_card(get_card(cid))
        for i in range(0, len(embeds), 10):
            if i == 0:
                await inter.response.send_message(embeds=embeds[:10], ephemeral=True)
            else:
                await inter.followup.send(embeds=embeds[i:i + 10], ephemeral=True)

    @grupo.command(name="comprar", description="Adquire uma mutação das cartas sorteadas, gastando símbolos.")
    @app_commands.describe(mutacao="Mutação (autocompletar mostra o que você pode pagar)")
    async def comprar(self, inter: discord.Interaction, mutacao: str):
        ch = personagem_ou_erro(inter)
        changes = asm.adquirir_mutacao(ch, mutacao)
        self._salvar(inter, ch, "mutação adquirida", mutacao)
        m = get_mutation(mutacao)
        e = embed_mutacao(m)
        e.title = f"🧬 {ch.nome} adquiriu: {m['nome']}"
        e.add_field(name="Recursos", value=texto_mudancas(changes), inline=False)
        await inter.response.send_message(embed=e)

    @comprar.autocomplete("mutacao")
    async def _ac_comprar(self, inter: discord.Interaction, atual: str):
        ch = self.bot.db.personagem_do_jogador(inter.guild.id, inter.user.id)
        if not ch:
            return []
        out = []
        for cid in ch.cartas_sorteadas:
            for m in get_card(cid)["mutacoes"]:
                if m["id"] in ch.mutacoes or atual.lower() not in m["nome"].lower():
                    continue
                paga = all(ch.pool_assimilacao.get(s, 0) >= q for s, q in m["custo"].items())
                nivel_ok = not m["min_E"] or ch.E >= m["min_E"]
                marca = "✅" if paga and nivel_ok else "🔒"
                out.append(app_commands.Choice(
                    name=f"{marca} {m['nome']} ({custo_texto(m['custo'])}{f', E{m['min_E']}+' if m['min_E'] else ''})"[:100],
                    value=m["id"]))
        return out[:25]

    @grupo.command(name="concluir", description="Conclui o processo de Assimilação (todos os símbolos gastos).")
    async def concluir(self, inter: discord.Interaction, jogador: discord.Member | None = None, forcar: bool = False):
        mestre = eh_mestre(inter)
        if (jogador and jogador.id != inter.user.id or forcar) and not mestre:
            raise RuleError("Somente o(a) Assimilador(a) conclui por outro jogador ou força a conclusão.")
        ch = personagem_ou_erro(inter, jogador)
        changes = concluir_assimilacao(ch, forcar=forcar)
        ch.cartas_sorteadas = []
        self._salvar(inter, ch, "Assimilação concluída", "forçada" if forcar else "")
        await inter.response.send_message("✅ Processo de Assimilação concluído.\n" + texto_mudancas(changes), ephemeral=True)

    @grupo.command(name="minhas", description="Lista suas mutações adquiridas, com texto oficial.")
    async def minhas(self, inter: discord.Interaction):
        ch = personagem_ou_erro(inter)
        if not ch.mutacoes:
            await inter.response.send_message("Você ainda não tem Assimilações.", ephemeral=True)
            return
        embeds = [embed_mutacao(get_mutation(mid)) for mid in ch.mutacoes if get_mutation(mid)]
        await inter.response.send_message(embeds=embeds[:10], ephemeral=True)

    @grupo.command(name="ativar", description="Paga o custo explícito (d/e) de ativação de uma mutação sua.")
    async def ativar(self, inter: discord.Interaction, mutacao: str):
        ch = personagem_ou_erro(inter)
        changes = asm.ativar_mutacao(ch, mutacao)
        self._salvar(inter, ch, "ativação de mutação", mutacao)
        m = get_mutation(mutacao)
        e = embed_mutacao(m)
        e.title = f"⚡ {ch.nome} ativou: {m['nome']}"
        e.add_field(name="Recursos", value=texto_mudancas(changes), inline=False)
        e.set_footer(text="O efeito narrativo é resolvido com o(a) Assimilador(a).")
        await inter.response.send_message(embed=e)

    @ativar.autocomplete("mutacao")
    async def _ac_ativar(self, inter: discord.Interaction, atual: str):
        ch = self.bot.db.personagem_do_jogador(inter.guild.id, inter.user.id)
        if not ch:
            return []
        out = []
        for mid in ch.mutacoes:
            m = get_mutation(mid)
            if m and m.get("custo_ativacao") and atual.lower() in m["nome"].lower():
                out.append(app_commands.Choice(name=f"{m['nome']} ({', '.join(f'{v} {k}' for k, v in m['custo_ativacao'].items())})"[:100],
                                               value=mid))
        return out[:25]

    # ------------------------------------------------------- catálogo (regras)
    @grupo.command(name="consultar", description="Consulta um card de Assimilação do livro.")
    @app_commands.choices(categoria=[app_commands.Choice(name=NOME_CAT[c], value=c) for c in CATEGORIAS])
    async def consultar(self, inter: discord.Interaction, categoria: app_commands.Choice[str], card: str | None = None):
        if card is None:
            cat = catalogo()["categorias"][categoria.value]
            lista = ", ".join(c["nome"].replace("Assimilação ", "") + f" ({c['valor']})"
                              for c in cards_da_categoria(categoria.value))
            e = discord.Embed(title=cat["nome"] + " " + cat["naipe"], description=cat["intro"][:3000], color=COR)
            e.add_field(name="Cards", value=lista[:1000])
            await inter.response.send_message(embed=e, ephemeral=True)
            return
        c = get_card(card)
        if not c:
            raise RuleError("Card não encontrado — use o autocompletar.")
        embeds = embeds_card(c)
        await inter.response.send_message(embeds=embeds[:10], ephemeral=True)

    @consultar.autocomplete("card")
    async def _ac_card(self, inter: discord.Interaction, atual: str):
        cat = inter.namespace.categoria
        cards = cards_da_categoria(cat) if cat in CATEGORIAS else [c for k in CATEGORIAS for c in cards_da_categoria(k)]
        return [app_commands.Choice(name=c["nome"][:100], value=c["id"]) for c in cards
                if atual.lower() in c["nome"].lower()][:25]

    @grupo.command(name="buscar", description="Busca mutações por nome (ex.: 'Ligeiro').")
    async def buscar_cmd(self, inter: discord.Interaction, termo: str):
        res = buscar(termo)
        if not res:
            await inter.response.send_message("Nada encontrado.", ephemeral=True)
            return
        await inter.response.send_message(embeds=[embed_mutacao(m) for m in res[:5]], ephemeral=True)


async def setup(bot):
    await bot.add_cog(AssimilationCog(bot))
