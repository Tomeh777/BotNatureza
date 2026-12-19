"""Assimilação RPG — bot de Discord. Inicie com:  python bot.py"""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

import config
from database.connection import Database

COGS = [
    "commands.character_commands",
    "commands.dice_commands",
    "commands.assimilation_commands",
    "commands.recovery_commands",
    "commands.admin_commands",
    "commands.conflict_commands",
    "commands.help_commands",
]


class AssimilacaoBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()          # slash commands não precisam de intents privilegiadas
        super().__init__(command_prefix=commands.when_mentioned, intents=intents, help_command=None)
        self.db = Database(config.DB_PATH)

    async def setup_hook(self) -> None:
        for cog in COGS:
            await self.load_extension(cog)
        if config.DEV_GUILD_ID:
            guild = discord.Object(id=config.DEV_GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self) -> None:
        logging.info("Conectado como %s (id %s)", self.user, self.user.id if self.user else "?")

    async def close(self) -> None:
        self.db.close()
        await super().close()


async def main() -> None:
    if not config.TOKEN:
        raise SystemExit("Defina DISCORD_TOKEN no arquivo .env (veja .env.example).")
    logging.basicConfig(level=logging.INFO)
    async with AssimilacaoBot() as bot:
        await bot.start(config.TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
