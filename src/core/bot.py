import asyncio
import os
from pathlib import Path
from typing import cast

import asyncpg
from discord import ClientUser, Intents
from discord.ext.commands import AutoShardedBot
from .logger import get_logger
from .help_command import CustomHelpCommand


class Bot(AutoShardedBot):
    def __init__(self, prefix: str):
        super().__init__(prefix, intents=Intents.all(), help_command=CustomHelpCommand())
        self._database_pools: list[asyncpg.Pool] = []

    def register_database_pool(self, pool: asyncpg.Pool) -> None:
        self._database_pools.append(pool)

    async def close(self) -> None:
        try:
            await asyncio.gather(
                *(pool.close() for pool in self._database_pools)
            )
        finally:
            await super().close()
        
    async def setup_hook(self):
        _logger = get_logger("bot.setup")
        cmd_folder_path = Path("commands")
        commands_folder = os.listdir("src"/cmd_folder_path)
        if '__pycache__' in commands_folder: commands_folder.remove('__pycache__')
        _logger.info(f'Found {len(commands_folder)} groups. Loading: {commands_folder}')
        for cog in commands_folder:
            path = str(cmd_folder_path/cog).replace(os.path.sep, ".")
            await self.load_extension(path)
        _logger.info('Finished setup_hook')
        
    async def on_ready(self):
        _logger = get_logger('bot.setup')
        _logger.info("Syncing commands.")
        await self.tree.sync()
        _logger.info('Commands synced.')
        bot_user = cast(ClientUser, self.user)
        _logger.info(f"Logged in as {bot_user}")
