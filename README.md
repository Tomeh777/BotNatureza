# Assimilação RPG — Bot de Discord

Bot (Python 3.10+, discord.py 2.x, SQLite) que automatiza as mecânicas do livro *Assimilação RPG*.
**Sem XP e sem inventário**, por decisão do projeto. Regras e dúvidas: [`docs/ESPECIFICACAO.md`](docs/ESPECIFICACAO.md).

> ⚠️ **Limitação importante:** o ambiente de desenvolvimento não tinha rede nem `discord.py`, então o bot **não foi executado contra o Discord real**. A lógica de regras (dados, conversão, recursos, saúde, mutações, conflitos, banco, permissões) está coberta por 132 testes. Botões/menus e a sincronização dos comandos precisam de um teste real seu. O teste estrutural valida nomes, descrições e limites da API, mas não substitui isso.

## Instalação
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # preencha DISCORD_TOKEN
python bot.py
```
Variáveis (`.env`, nunca versionado): `DISCORD_TOKEN` (obrigatória), `DB_PATH` (padrão `assimilacao.db`), `DEV_GUILD_ID` (sincroniza comandos só nesse servidor, instantâneo), `ROLL_TIMEOUT_SECONDS` (padrão 900).

## Portal do Discord
1. https://discord.com/developers/applications → New Application → Bot → copie o token para o `.env`.
2. OAuth2 → URL Generator: escopos `bot` e `applications.commands`; permissões: Send Messages, Embed Links, Use Slash Commands.
3. Não são necessárias intents privilegiadas.
4. No servidor, rode `/config cargo-assimilador` para definir o cargo do Assimilador (quem tem Gerenciar Servidor/Administrador também conta).

## Comandos
- **Jogador:** `/criar`, `/ficha`, `/editar`, `/aptidao`, `/caracteristica`, `/rolar`, `/dados`, `/resultado`, `/historico`, `/saude`, `/recursos ver|gastar`, `/recuperacao`, `/assimilacao` (testar, sortear, cartas, comprar, concluir, minhas, ativar, consultar, buscar), `/regras`, `/ajuda`.
- **Assimilador:** `/mestre` (fichas, ficha, dano, curar, repouso, tratamento, perder-d, recuperar-d, fim-de-cena, clareza, cabo-de-guerra, suscetivel, pedir-teste, conceder-mutacao, remover-mutacao, aptidao, caracteristica, nova-sessao, excluir-personagem, rolar, historico-ficha, recuperacao), `/conflito` (iniciar, ver, objetivo, adicionar, investir, transferir, cumprir, ativacao-de-ameaca, neutralizar, rodada, encerrar), `/config`.

## Como funciona uma rolagem
`/rolar` mostra os dados e símbolos; o **jogador escolhe** quais manter (limite oficial), confirma, aplica ajustes opcionais (B anula C, Perseverança, mutações) e finaliza. O resultado mostra personagem, aptidão, dados, símbolos, mantidos, custos (antes → depois) e vai ao histórico.

## Testes
```bash
pip install pytest && python -m pytest tests -q
```
(sem `discord.py` o teste estrutural usa um stub).

## Manutenção
- Banco SQLite em `DB_PATH`; faça backup copiando o arquivo. Migrações: `database/migrations/README.md`.
- Catálogos em `data/*.json` (cartas e Características). Corrigir um texto de mutação = editar o JSON (ids estáveis).
- Mutações sem molde reconhecido são lembretes manuais; o Assimilador aplica o efeito.

## Limitações conhecidas
- Views de rolagem expiram em 15 min; rolagem não finalizada não entra no histórico, e os recursos são cobrados no início.
- Empenho/Perseverança 1x por rodada não são impostos.
- Catálogo de cartas transcrito visualmente; revisar. Singulares podem estar incompletas.
- Veja as 14 dúvidas pendentes na especificação.
