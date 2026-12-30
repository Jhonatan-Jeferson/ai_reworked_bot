"""Consulta administrativa, somente leitura, de perfis e personagens."""

from __future__ import annotations

from uuid import UUID

import asyncpg
from discord import ButtonStyle, Colour, Interaction, SelectOption, ui

from database.models import (
    BankTransaction,
    Character,
    CharacterAdventure,
    User,
    UserAdventure,
)

from ..bank import format_currency, parse_balance
from .components.bank_statement import BankStatementView
from .components.history_views import (
    CharacterAdventureHistoryView,
    UserProgressHistoryView,
)
from .components.progress_modal import ProgressModal


class _AdminCharacterSelect(ui.Select["AdminProfileView"]):
    def __init__(self, view: AdminProfileView) -> None:
        page_start = view.page * 25
        options = [
            SelectOption(
                label=f"{index}. {character.name or 'Personagem sem nome'}"[:100],
                value=str(character.id),
                default=character.id == view.selected_id,
            )
            for index, character in enumerate(
                view.characters[page_start : page_start + 25],
                start=page_start + 1,
            )
            if character.id is not None
        ]
        super().__init__(placeholder="Selecione um personagem", options=options)

    async def callback(self, interaction: Interaction) -> None:
        assert isinstance(self.view, AdminProfileView)
        profile = self.view
        if interaction.user.id != profile.admin_id:
            await interaction.response.send_message(
                "Apenas o administrador que abriu esta consulta pode usá-la.",
                ephemeral=True,
            )
            return
        profile.selected_id = UUID(self.values[0])
        selected_index = next(
            index
            for index, character in enumerate(profile.characters)
            if character.id == profile.selected_id
        )
        profile.page = selected_index // 25
        profile._render()
        await interaction.response.edit_message(view=profile)


class _AdminProfileButton(ui.Button["AdminProfileView"]):
    def __init__(self, action: str, disabled: bool) -> None:
        label = {
            "history": "Histórico de aventuras",
            "statement": "Extrato bancário",
            "progress": "Histórico de PA",
            "add_progress": "Registrar PA retroativo",
            "previous": "Anterior",
            "next": "Próxima",
        }[action]
        super().__init__(
            label=label,
            style=ButtonStyle.secondary,
            disabled=disabled,
        )
        self.action = action

    async def callback(self, interaction: Interaction) -> None:
        assert isinstance(self.view, AdminProfileView)
        profile = self.view
        if interaction.user.id != profile.admin_id:
            await interaction.response.send_message(
                "Apenas o administrador que abriu esta consulta pode usá-la.",
                ephemeral=True,
            )
            return

        if self.action in ("previous", "next"):
            profile.page += -1 if self.action == "previous" else 1
            profile._render()
            await interaction.response.edit_message(view=profile)
            return

        if self.action == "add_progress":
            await interaction.response.send_modal(
                ProgressModal(
                    profile.account,
                    profile.admin_id,
                )
            )
            return

        if self.action == "progress":
            records = await UserAdventure.get_history_by_user_id(
                profile.pool,
                profile.account.id,
            )
            await interaction.response.send_message(
                view=UserProgressHistoryView(
                    profile.target_name,
                    records,
                    profile.admin_id,
                ),
                ephemeral=True,
            )
            return

        character = profile.selected_character()
        if character is None or character.id is None:
            await interaction.response.send_message(
                "Selecione um personagem primeiro.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        if self.action == "history":
            records = await CharacterAdventure.get_history_by_char_id(
                profile.pool,
                character.id,
            )
            view = CharacterAdventureHistoryView(
                character.name or "Personagem",
                records,
                profile.admin_id,
            )
        else:
            transactions = await BankTransaction.get_by_character_id(
                profile.pool,
                character.id,
                limit=None,
            )
            view = BankStatementView(
                character,
                transactions,
                profile.admin_id,
            )
        await interaction.followup.send(view=view, ephemeral=True)


class AdminProfileView(ui.LayoutView):
    """Mostra dados do perfil e permite consultar ficha, histórico e extrato."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        account: User,
        target_name: str,
        characters: list[Character],
        admin_id: int,
    ) -> None:
        super().__init__(timeout=300)
        self.pool = pool
        self.account = account
        self.target_name = target_name
        self.characters = characters
        self.admin_id = admin_id
        self.selected_id = characters[0].id if characters else None
        self.page = 0
        self._render()

    def selected_character(self) -> Character | None:
        return next(
            (
                character
                for character in self.characters
                if character.id == self.selected_id
            ),
            None,
        )

    def _render(self) -> None:
        self.clear_items()
        page_count = max(1, (len(self.characters) + 24) // 25)
        self.page = min(self.page, page_count - 1)
        character = self.selected_character()
        profile_text = (
            f"**Progresso:** {self.account.progress} PA\n"
            f"**Personagens:** {len(self.characters)}"
        )
        if character is not None:
            balance = parse_balance(character.money)
            balance_text = (
                format_currency(balance)
                if balance is not None
                else "Saldo inválido"
            )
            profile_text += (
                f"\n\n### {character.name or 'Personagem sem nome'}\n"
                f"**Classe:** {character.character_class or 'Não informada'}\n"
                f"**Espécie:** {character.specie or 'Não informada'}\n"
                f"**XP:** {character.xp} · **Nível:** {character.level}\n"
                f"**Rank:** {character.rank}\n"
                f"**Saldo:** {balance_text}"
            )

        contents: list[ui.Item] = [
            ui.TextDisplay(f"### Consulta de {self.target_name}\n\n{profile_text}")
        ]
        if self.characters:
            contents.append(ui.ActionRow(_AdminCharacterSelect(self)))
            if page_count > 1:
                contents.append(
                    ui.ActionRow(
                        _AdminProfileButton("previous", self.page == 0),
                        _AdminProfileButton(
                            "next",
                            self.page >= page_count - 1,
                        ),
                    )
                )
            contents.append(
                ui.ActionRow(
                    _AdminProfileButton("history", False),
                    _AdminProfileButton("statement", False),
                )
            )
        else:
            contents.append(ui.TextDisplay("Este usuário não possui personagens."))

        contents.append(
            ui.ActionRow(
                _AdminProfileButton("progress", False),
                _AdminProfileButton("add_progress", False),
            )
        )
        self.add_item(ui.Container(*contents, accent_colour=Colour.blurple()))
