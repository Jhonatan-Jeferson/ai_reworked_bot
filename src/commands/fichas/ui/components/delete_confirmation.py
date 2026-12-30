"""View Components V2 para confirmação de exclusão."""

from __future__ import annotations

from typing import TYPE_CHECKING

from discord import Colour, Interaction, ui

from database.models import Character

from ..buttons.delete_confirmation import DeleteConfirmationButton

if TYPE_CHECKING:
    from ..character_manager import CharacterManagerView


class DeleteConfirmationView(ui.LayoutView):
    """Confirmação explícita antes de excluir um personagem."""

    def __init__(
        self,
        manager: CharacterManagerView,
        character: Character,
    ) -> None:
        super().__init__(timeout=60)
        self.manager = manager
        self.character = character
        self._show_confirmation()

    async def interaction_check(self, interaction: Interaction) -> bool:
        if interaction.user.id == self.manager.owner_id:
            return True
        await interaction.response.send_message(
            "Apenas o dono da conta pode confirmar a exclusão.",
            ephemeral=True,
        )
        return False

    async def handle_confirmation(
        self,
        confirm: bool,
        interaction: Interaction,
    ) -> None:
        if not confirm:
            self._show_result("Exclusão cancelada.")
            await interaction.response.edit_message(
                content=None,
                embeds=[],
                attachments=[],
                view=self,
            )
            return

        deleted = await self.character.delete()
        if not deleted:
            self._show_result("Este personagem já não está disponível.")
            await interaction.response.edit_message(
                content=None,
                embeds=[],
                attachments=[],
                view=self,
            )
            return

        self.manager.characters = [
            character
            for character in self.manager.characters
            if character.id != self.character.id
        ]
        self.manager.selected_id = (
            self.manager.characters[0].id if self.manager.characters else None
        )
        self.manager.current_page = 0
        self.manager._render()
        self._show_result("Personagem excluído.")
        await interaction.response.edit_message(
            content=None,
            embeds=[],
            attachments=[],
            view=self,
        )
        await self.manager.refresh_panel()

    def _show_confirmation(self) -> None:
        self.clear_items()
        self.add_item(
            ui.Container(
                ui.TextDisplay(
                    "### Confirmar exclusão\n\n"
                    f"Excluir **{self.character.name or 'Personagem sem nome'}**?"
                ),
                ui.ActionRow(
                    DeleteConfirmationButton(confirm=True),
                    DeleteConfirmationButton(confirm=False),
                ),
                accent_colour=Colour.red(),
            )
        )

    def _show_result(self, message: str) -> None:
        self.clear_items()
        self.add_item(
            ui.Container(
                ui.TextDisplay(message),
                accent_colour=Colour.dark_grey(),
            )
        )
