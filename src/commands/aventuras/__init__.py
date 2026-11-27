"""Módulo de comandos de aventuras."""

from discord.ext.commands import AutoShardedBot

from core.logger import get_logger
from database.connection import get_database_connection
from .cog import AventurasCog


async def setup(client: AutoShardedBot) -> None:
    """Registra o cog de aventuras no bot."""
    _logger = get_logger("Aventuras.setup")
    _logger.info("Loading aventuras cog.")
    connection = await get_database_connection()
    await client.add_cog(AventurasCog(client, connection))
    _logger.info("Loaded Aventuras cog.")
