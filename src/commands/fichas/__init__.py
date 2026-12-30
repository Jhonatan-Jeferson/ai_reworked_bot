"""Extensão de comandos para gerenciamento de fichas."""

from core.bot import Bot
from core.logger import get_logger
from database.connection import get_database_pool

from .cog import FichasCog


async def setup(client: Bot) -> None:
    """Registra o cog de fichas no bot."""
    logger = get_logger("Fichas.setup")
    logger.info("Loading fichas cog.")
    pool = await get_database_pool()
    client.register_database_pool(pool)
    await client.add_cog(FichasCog(client, pool))
    logger.info("Loaded fichas cog.")