"""Interfaces de usuário em Components V2 para geração de recompensas de aventura."""

from discord import (
    ButtonStyle,
    Colour,
    Interaction,
    Member,
    Message,
    SelectOption,
    SeparatorSpacing,
    User,
    ui,
)

from ..rewards import generate_loot_reward


class TipoSelect(ui.Select["LootgenView"]):
    """Menu de seleção do tipo de aventura."""

    def __init__(self, user_id: int, selected: str | None = None) -> None:
        options = [
            SelectOption(
                label="Missão",
                value="missao",
                description="Seleciona as recompensas de missão",
                default=(selected == "missao"),
            ),
            SelectOption(
                label="Caçada",
                value="cacada",
                description="Seleciona as recompensas de caçada",
                default=(selected == "cacada"),
            ),
        ]
        super().__init__(placeholder="Selecione o Tipo", options=options)
        self.user_id = user_id

    async def callback(self, interaction: Interaction) -> None:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "Apenas quem executou o comando pode usar este menu.",
                ephemeral=True,
            )
            return
        assert self.view is not None
        self.view.selected_type = self.values[0]
        await interaction.response.defer()


class RankSelect(ui.Select["LootgenView"]):
    """Menu de seleção do rank da aventura."""

    def __init__(self, user_id: int, selected: str | None = None) -> None:
        ranks: tuple[str, ...] = ("membro", "batedor", "capitao", "comandante", "general")
        options = [
            SelectOption(
                label=rank,
                value=rank,
                description=f"Seleciona o rank {rank}",
                default=(selected == rank),
            )
            for rank in ranks
        ]
        super().__init__(placeholder="Selecione o Rank", options=options)
        self.user_id = user_id

    async def callback(self, interaction: Interaction) -> None:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message(
                "Apenas quem executou o comando pode usar este menu.",
                ephemeral=True,
            )
            return
        assert self.view is not None
        self.view.selected_rank = self.values[0]
        await interaction.response.defer()


class RollButton(ui.Button["LootgenView"]):
    """Botão para rolar ou re-rolar a recompensa no componente."""

    def __init__(self, has_reward: bool = False) -> None:
        super().__init__(
            label="Re-rolar" if has_reward else "Rolar",
            style=ButtonStyle.blurple,
            emoji="🎲",
        )

    async def callback(self, interaction: Interaction) -> None:
        assert self.view is not None
        if interaction.user.id != self.view.author.id:
            await interaction.response.send_message(
                "Apenas quem executou o comando pode rolar esta recompensa.",
                ephemeral=True,
            )
            return

        if not self.view.selected_type or not self.view.selected_rank:
            await interaction.response.send_message(
                "Nada selecionado!",
                ephemeral=True,
            )
            return

        reward_message = self.view.reward_message
        is_reroll = reward_message is not None
        loot = generate_loot_reward(
            self.view.selected_rank,
            self.view.selected_type,
            user_id=interaction.user.id,
            is_reroll=is_reroll,
        )
        if loot is None:
            await interaction.response.send_message(
                "Não foi possível gerar a recompensa para os valores selecionados.",
                ephemeral=True,
            )
            return

        if reward_message is None:
            await interaction.response.send_message(loot)
            self.view.reward_message = await interaction.original_response()
        else:
            await interaction.response.defer()
            await reward_message.edit(content=loot)
        self.view.set_reward(loot)


class LootgenView(ui.LayoutView):
    """Componente V2 para seleção de tipo/rank, exibição e re-rolagem de recompensa."""

    def __init__(self, author: User | Member) -> None:
        super().__init__(timeout=300)
        self.author = author
        self.selected_type: str | None = None
        self.selected_rank: str | None = None
        self.reward_text: str | None = None
        self.reward_message: Message | None = None
        self.reroll_count = 0
        self._render()

    def _render(self) -> None:
        self.clear_items()
        type_labels: dict[str, str] = {
            "missao": "Missão",
            "cacada": "Caçada",
        }

        if self.reward_text is not None and self.selected_type and self.selected_rank:
            type_label = type_labels.get(self.selected_type, self.selected_type.title())
            header = f"### 💰 Recompensa — {type_label} ({self.selected_rank.title()})"
            if self.reroll_count > 0:
                header += f" • Re-rolagem #{self.reroll_count}"
        else:
            header = "### 💰 Gerador de Recompensas"

        self.add_item(
            ui.Container(
                ui.TextDisplay(header),
                ui.TextDisplay(f"{self.author.mention}"),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.TextDisplay(
                    "Selecione um tipo (caçada ou missão) e um rank abaixo para gerar a recompensa."
                ),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.ActionRow(TipoSelect(self.author.id, self.selected_type)),
                ui.ActionRow(RankSelect(self.author.id, self.selected_rank)),
                ui.ActionRow(RollButton(has_reward=self.reward_text is not None)),
                accent_colour=Colour.gold(),
            )
        )

    def set_reward(self, reward_text: str) -> None:
        """Atualiza o estado da recompensa sem alterar o componente V2."""
        if self.reward_text is not None:
            self.reroll_count += 1
        self.reward_text = reward_text
