from discord.ext.commands import AutoShardedBot
from .cog import Dices
from core.logger import get_logger

async def setup(client: AutoShardedBot):
    _logger = get_logger('Dices.setup')
    _logger.info("Loading dice cog.")
    await client.add_cog(Dices(client))
    _logger.info('Loaded Dices cog.')

