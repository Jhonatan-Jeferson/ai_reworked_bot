"""GroupCog de aventuras e geração de recompensas."""

import asyncpg
from discord.ext.commands import AutoShardedBot, Context, GroupCog, hybrid_command

from .ui import LootgenView


class AventurasCog(GroupCog, group_name="aventuras"):
    """Núcleo responsável por aventuras e geração de recompensas."""

    def __init__(
        self, client: AutoShardedBot, connection: asyncpg.Connection
    ) -> None:
        super().__init__()
        self.client = client
        self.connection = connection

    @hybrid_command(name="lootgen", description="Cria a interface de lootgen")
    async def lootgen(self, ctx: Context) -> None:
        """Cria a interface de lootgen."""
        view = LootgenView(ctx.author)
        await ctx.reply(view=view)
