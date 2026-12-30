"""Select para escolher o personagem exibido no painel."""

from typing import TYPE_CHECKING
from uuid import UUID

from discord import Interaction, SelectOption, ui

from database.models import Character

if TYPE_CHECKING:
    from ..character_manager import CharacterManagerView


class CharacterSelect(ui.Select["CharacterManagerView"]):
    """Seleciona um personagem da conta."""

    def __init__(
        self,
        characters: list[Character],
        page: int,
        selected_id: UUID | None,
    ) -> None:
        page_start = page * 25
        options = [
            SelectOption(
                label=(
                    f"{index}. {character.name or 'Personagem sem nome'}"
                )[:100],
                value=str(character.id),
                description=f"XP: {character.xp}",
                default=(character.id == selected_id),
            )
            for index, character in enumerate(
                characters[page_start : page_start + 25],
                start=page_start + 1,
            )
            if character.id is not None
        ]
        super().__init__(
            placeholder="Selecione um personagem",
            options=options,
        )

    async def callback(self, interaction: Interaction) -> None:
        assert self.view is not None
        manager = self.view
        manager.select_character(UUID(self.values[0]))
        await interaction.response.defer()
        await manager.refresh_panel()
