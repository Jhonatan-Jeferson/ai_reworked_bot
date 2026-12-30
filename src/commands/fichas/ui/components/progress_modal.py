"""Modal de ajuste do progresso da conta."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from discord import Interaction, ui

from database.models import User

if TYPE_CHECKING:
    from ..character_manager import CharacterManagerView


class ProgressModal(ui.Modal):
    """Permite registrar um ajuste de PA com descrição e data."""

    def __init__(
        self,
        account: User,
        owner_id: int,
        manager: CharacterManagerView | None = None,
    ) -> None:
        super().__init__(title="Atualizar progresso")
        self.manager = manager
        self.account = account
        self.owner_id = owner_id
        self.amount = ui.TextInput(
            label="Pontos a adicionar (negativo para remover)",
            placeholder="Ex.: 3 ou -2",
            min_length=1,
            max_length=8,
        )
        self.description = ui.TextInput(
            label="Descrição do lançamento",
            placeholder="Ex.: ajuste retroativo da sessão",
            min_length=1,
            max_length=300,
        )
        self.record_date = ui.TextInput(
            label="Data do registro (DD/MM/AAAA)",
            default=date.today().strftime("%d/%m/%Y"),
            min_length=10,
            max_length=10,
        )
        self.add_item(self.amount)
        self.add_item(self.description)
        self.add_item(self.record_date)

    async def on_submit(self, interaction: Interaction) -> None:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Apenas quem abriu o painel pode registrar esta alteração.",
                ephemeral=True,
            )
            return

        try:
            change = int(self.amount.value)
        except ValueError:
            await interaction.response.send_message(
                "Informe uma quantidade inteira de pontos.",
                ephemeral=True,
            )
            return

        try:
            created_at = datetime.strptime(
                self.record_date.value,
                "%d/%m/%Y",
            ).date()
        except ValueError:
            await interaction.response.send_message(
                "Informe a data no formato DD/MM/AAAA.",
                ephemeral=True,
            )
            return

        description = self.description.value.strip()
        if not description:
            await interaction.response.send_message(
                "A descrição do lançamento não pode ficar vazia.",
                ephemeral=True,
            )
            return

        progress = await self.account.add_progress(
            change,
            description,
            created_at,
        )
        if progress is None:
            await interaction.response.send_message(
                "A conta não está disponível ou o progresso ficaria fora do limite.",
                ephemeral=True,
            )
            return

        self.account.progress = progress
        await interaction.response.send_message(
            f"Progresso atualizado: **{self.account.progress}** pontos.",
            ephemeral=True,
        )
        if self.manager is not None:
            await self.manager.refresh_panel()
