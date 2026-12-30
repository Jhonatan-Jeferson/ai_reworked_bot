"""Módulo de comandos de aventuras."""

from core.bot import Bot
from core.logger import get_logger
from database.connection import get_database_pool
from .cog import AventurasCog, RecompensaCog


async def setup(client: Bot) -> None:
    """Registra o cog de aventuras no bot."""
    _logger = get_logger("Aventuras.setup")
    _logger.info("Loading aventuras cog.")
    pool = await get_database_pool()
    client.register_database_pool(pool)
    await client.add_cog(AventurasCog(client, pool))
    await client.add_cog(RecompensaCog(pool))
    _logger.info("Loaded aventuras and recompensa cogs.")
