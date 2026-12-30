"""Botão para confirmar ou cancelar a exclusão de um personagem."""

from typing import TYPE_CHECKING

from discord import ButtonStyle, Interaction, ui

if TYPE_CHECKING:
    from ..components.delete_confirmation import DeleteConfirmationView


class DeleteConfirmationButton(ui.Button["DeleteConfirmationView"]):
    """Encaminha a decisão de exclusão para a view de confirmação."""

    def __init__(self, confirm: bool) -> None:
        super().__init__(
            label="Confirmar exclusão" if confirm else "Cancelar",
            style=ButtonStyle.danger if confirm else ButtonStyle.secondary,
        )
        self.confirm = confirm

    async def callback(self, interaction: Interaction) -> None:
        assert self.view is not None
        await self.view.handle_confirmation(self.confirm, interaction)
