"""GroupCog de aventuras e geração de recompensas."""

from datetime import date

import asyncpg
from discord import Interaction, app_commands
from discord.ext.commands import (
    AutoShardedBot,
    Cog,
    Context,
    GroupCog,
    hybrid_command,
)

from database.models import Adventure, User

from .ui import AdventureParticipationView, LootgenView


class AventurasCog(GroupCog, group_name="aventuras"):
    """Comandos do grupo de aventuras."""

    def __init__(
        self, client: AutoShardedBot, pool: asyncpg.Pool
    ) -> None:
        super().__init__()
        self.client = client
        self.pool = pool

    @hybrid_command(name="lootgen", description="Cria a interface de lootgen")
    async def lootgen(self, ctx: Context) -> None:
        """Cria a interface de lootgen."""
        view = LootgenView(ctx.author)
        await ctx.reply(view=view)


class RecompensaCog(Cog):
    """Comando de criação e registro de uma aventura."""

    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    @app_commands.command(
        name="recompensa",
        description="Publica uma aventura e registra seus participantes",
    )
    @app_commands.describe(
        titulo="Título da aventura",
        participantes="Número máximo de participantes",
        tipo="Tipo da aventura",
        recompensas="Recompensas concedidas ao grupo",
        descricao="Resumo da aventura",
        xp="XP por participante (padrão conforme o tipo)",
        pa="PA por participante (padrão conforme o tipo)",
    )
    @app_commands.choices(
        tipo=[
            app_commands.Choice(name="Missão", value="missao"),
            app_commands.Choice(name="Caçada", value="cacada"),
        ]
    )
    async def recompensa(
        self,
        interaction: Interaction,
        titulo: str,
        participantes: app_commands.Range[int, 1, 10],
        tipo: str,
        recompensas: str,
        descricao: str = "",
        xp: int | None = None,
        pa: int | None = None,
    ) -> None:
        """Publica uma aventura e permite registrar XP, PA e participação."""
        title = titulo.strip()
        reward_text = recompensas.strip()
        description = descricao.strip()
        if not title or len(title) > 100:
            await interaction.response.send_message(
                "O título deve ter entre 1 e 100 caracteres.",
                ephemeral=True,
            )
            return
        if len(reward_text) > 1000 or len(description) > 1000:
            await interaction.response.send_message(
                "Recompensas e descrição devem ter no máximo 1000 caracteres.",
                ephemeral=True,
            )
            return
        if tipo not in ("missao", "cacada"):
            await interaction.response.send_message(
                "Selecione o tipo missão ou caçada.",
                ephemeral=True,
            )
            return

        default_xp, default_pa = (5, 4) if tipo == "missao" else (2, 1)
        xp_award = default_xp if xp is None else xp
        progression_award = default_pa if pa is None else pa
        if not (0 <= xp_award <= 32767 and 0 <= progression_award <= 32767):
            await interaction.response.send_message(
                "XP e PA devem estar entre 0 e 32767.",
                ephemeral=True,
            )
            return

        master_id = str(interaction.user.id)
        await User.get_by_id(self.pool, master_id)
        adventure = Adventure(
            pool=self.pool,
            name=title,
            description=description or None,
            adventure_type=tipo,
            master_id=master_id,
            progression=progression_award,
            xp=xp_award,
            rewards=reward_text or None,
            date=date.today(),
        )
        await adventure.save()

        view = AdventureParticipationView(
            self.pool,
            adventure,
            interaction.user,
            participantes,
        )
        await interaction.response.send_message(view=view)
        view.message = await interaction.original_response()
