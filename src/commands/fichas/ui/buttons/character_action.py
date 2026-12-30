"""Botões de ações do painel do personagem."""

from typing import TYPE_CHECKING

from discord import ButtonStyle, Interaction, ui

if TYPE_CHECKING:
    from ..character_manager import CharacterManagerView


class CharacterActionButton(ui.Button["CharacterManagerView"]):
    """Encaminha uma ação do painel para seu organizador."""

    _labels: dict[str, tuple[str, ButtonStyle]] = {
        "create": ("Criar personagem", ButtonStyle.success),
        "edit": ("Editar", ButtonStyle.primary),
        "xp": ("Adicionar/remover XP", ButtonStyle.primary),
        "delete": ("Excluir", ButtonStyle.danger),
        "progress": ("Atualizar progresso", ButtonStyle.secondary),
        "deposit": ("Depositar", ButtonStyle.success),
        "withdraw": ("Sacar", ButtonStyle.secondary),
        "statement": ("Extrato", ButtonStyle.secondary),
        "adventure_history": ("Histórico de aventuras", ButtonStyle.secondary),
        "progress_history": ("Histórico de PA", ButtonStyle.secondary),
        "previous": ("Anterior", ButtonStyle.secondary),
        "next": ("Próxima", ButtonStyle.secondary),
    }

    def __init__(self, action: str, *, disabled: bool = False) -> None:
        label, style = self._labels[action]
        super().__init__(label=label, style=style, disabled=disabled)
        self.action = action

    async def callback(self, interaction: Interaction) -> None:
        assert self.view is not None
        await self.view.handle_action(self.action, interaction)
