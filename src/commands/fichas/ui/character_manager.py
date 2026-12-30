"""Painel Components V2 para o gerenciamento de fichas."""

from uuid import UUID

import asyncpg
from discord import (
    Colour,
    Interaction,
    Member,
    Message,
    SeparatorSpacing,
    User as DiscordUser,
    ui,
)

from database.models import (
    BankTransaction,
    Character,
    CharacterAdventure,
    User,
    UserAdventure,
)

from ..bank import parse_balance
from .buttons.character_action import CharacterActionButton
from .components.bank_statement import BankStatementView
from .components.history_views import (
    CharacterAdventureHistoryView,
    UserProgressHistoryView,
)
from .components.character_modals import (
    BankAmountModal,
    CreateCharacterModal,
    EditCharacterModal,
    ProgressModal,
    XpModal,
)
from .components.delete_confirmation import DeleteConfirmationView
from .selects.character_select import CharacterSelect


class CharacterManagerView(ui.LayoutView):
    """Painel de gerenciamento restrito ao dono da conta."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        account: User,
        owner: DiscordUser | Member,
        characters: list[Character],
    ) -> None:
        super().__init__(timeout=300)
        self.pool = pool
        self.account = account
        self.owner_id = owner.id
        self.owner_name = owner.display_name if isinstance(owner, Member) else owner.name
        self.characters = characters
        self.selected_id = characters[0].id if characters else None
        self.current_page = 0
        self.panel_message: Message | None = None
        self._render()

    async def interaction_check(self, interaction: Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message(
            "Apenas quem abriu este painel pode usá-lo.",
            ephemeral=True,
        )
        return False

    def selected_character(self) -> Character | None:
        return next(
            (
                character
                for character in self.characters
                if character.id == self.selected_id
            ),
            None,
        )

    def select_character(self, character_id: UUID) -> None:
        self.selected_id = character_id
        selected_index = next(
            index
            for index, character in enumerate(self.characters)
            if character.id == character_id
        )
        self.current_page = selected_index // 25

    async def handle_action(self, action: str, interaction: Interaction) -> None:
        if action == "create":
            await interaction.response.send_modal(CreateCharacterModal(self))
            return
        if action == "progress":
            await interaction.response.send_modal(
                ProgressModal(
                    self.account,
                    self.owner_id,
                    self,
                )
            )
            return
        if action == "progress_history":
            records = await UserAdventure.get_history_by_user_id(
                self.pool,
                self.account.id,
            )
            await interaction.response.send_message(
                view=UserProgressHistoryView(
                    self.owner_name,
                    records,
                    self.owner_id,
                ),
                ephemeral=True,
            )
            return
        if action in ("previous", "next"):
            page_count = (len(self.characters) + 24) // 25
            page_change = -1 if action == "previous" else 1
            self.current_page = min(
                max(self.current_page + page_change, 0),
                page_count - 1,
            )
            await interaction.response.defer()
            await self.refresh_panel()
            return

        character = await self.require_character(interaction)
        if character is None:
            return
        if action == "edit":
            await interaction.response.send_modal(EditCharacterModal(self, character))
        elif action == "xp":
            await interaction.response.send_modal(XpModal(self, character))
        elif action == "delete":
            await interaction.response.send_message(
                view=DeleteConfirmationView(self, character),
                ephemeral=True,
            )
        elif action in ("deposit", "withdraw"):
            transaction_type = "deposito" if action == "deposit" else "saque"
            await interaction.response.send_modal(
                BankAmountModal(self, character, transaction_type)
            )
        elif action == "statement":
            if character.id is None:
                await interaction.response.send_message(
                    "Não foi possível identificar este personagem.",
                    ephemeral=True,
                )
                return
            await interaction.response.defer(ephemeral=True)
            transactions = await BankTransaction.get_by_character_id(
                self.pool,
                character.id,
                limit=None,
            )
            await interaction.followup.send(
                view=BankStatementView(
                    character,
                    transactions,
                    interaction.user.id,
                ),
                ephemeral=True,
            )
        elif action == "adventure_history":
            if character.id is None:
                await interaction.response.send_message(
                    "Não foi possível identificar este personagem.",
                    ephemeral=True,
                )
                return
            await interaction.response.defer(ephemeral=True)
            records = await CharacterAdventure.get_history_by_char_id(
                self.pool,
                character.id,
            )
            await interaction.followup.send(
                view=CharacterAdventureHistoryView(
                    character.name or "Personagem",
                    records,
                    interaction.user.id,
                ),
                ephemeral=True,
            )

    def _render(self) -> None:
        self.clear_items()
        page_count = max(1, (len(self.characters) + 24) // 25)
        self.current_page = min(self.current_page, page_count - 1)
        character = self.selected_character()
        if character is None:
            title = f"### Personagens de {self.owner_name}"
            page_start = self.current_page * 25
            description = (
                "\n".join(
                    f"• **{index}.** {item.name or 'Personagem sem nome'}"
                    for index, item in enumerate(
                        self.characters[page_start : page_start + 25],
                        start=page_start + 1,
                    )
                )
                or "Nenhum personagem cadastrado."
            )
        else:
            character_number = self.characters.index(character) + 1
            balance = parse_balance(character.money)
            if balance is None:
                balance_text = "💰 Saldo inválido"
            else:
                platinum, remainder = divmod(balance, 1000)
                gold, remainder = divmod(remainder, 100)
                silver, copper = divmod(remainder, 10)
                balance_text = (
                    f"🪙 Platina: {platinum}pp\n"
                    f"🪙 Ouro: {gold}gp\n"
                    f"🪙 Prata: {silver}sp\n"
                    f"🪙 Cobre: {copper}cp"
                )
            title = (
                f"### {character_number}. "
                f"{character.name or 'Personagem sem nome'}\n"
                f"-# ID: {character.id or 'indisponível'}"
            )
            description = (
                f"🎭 **Classe:** {character.character_class or 'Não informada'}\n"
                f"🧬 **Espécie:** {character.specie or 'Não informada'}\n"
                f"✨ **XP:** {character.xp}\n"
                f"📈 **Nível:** {character.level}\n"
                f"🏅 **Rank:** {character.rank}\n\n"
                f"{balance_text}"
            )

        title_display = ui.TextDisplay(title)
        if character is not None and character.image and character.image.startswith(
            "https://"
        ):
            title_item = ui.Section(
                title_display,
                accessory=ui.Thumbnail(
                    media=character.image,
                    description=character.name or "Personagem",
                ),
            )
        else:
            title_item = title_display

        items = [
            title_item,
            ui.Separator(visible=True, spacing=SeparatorSpacing.small),
            ui.TextDisplay(description),
        ]
        if self.characters:
            items.append(
                ui.ActionRow(
                    CharacterSelect(
                        self.characters,
                        self.current_page,
                        self.selected_id,
                    )
                )
            )
            if page_count > 1:
                items.append(
                    ui.ActionRow(
                        CharacterActionButton(
                            "previous",
                            disabled=self.current_page == 0,
                        ),
                        CharacterActionButton(
                            "next",
                            disabled=self.current_page >= page_count - 1,
                        ),
                    )
                )
        items.extend(
            [
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.ActionRow(
                    CharacterActionButton("create"),
                    CharacterActionButton("delete"),
                ),
                ui.ActionRow(
                    CharacterActionButton("edit"),
                    CharacterActionButton("xp"),
                    CharacterActionButton("adventure_history"),
                ),
                ui.ActionRow(
                    CharacterActionButton("deposit"),
                    CharacterActionButton("withdraw"),
                    CharacterActionButton("statement"),
                ),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.TextDisplay(
                    "### Conta\n"
                    f"📊 **Progresso:** {self.account.progress}"
                ),
                ui.ActionRow(
                    CharacterActionButton("progress"),
                    CharacterActionButton("progress_history"),
                ),
            ]
        )
        self.add_item(ui.Container(*items, accent_colour=Colour.blurple()))

    async def refresh_panel(self) -> None:
        if self.panel_message is not None:
            self._render()
            await self.panel_message.edit(
                content=None,
                embeds=[],
                attachments=[],
                view=self,
            )

    async def require_character(self, interaction: Interaction) -> Character | None:
        character = self.selected_character()
        if character is None:
            await interaction.response.send_message(
                "Selecione um personagem primeiro.",
                ephemeral=True,
            )
        return character
