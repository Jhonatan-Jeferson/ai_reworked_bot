"""Components V2 para registrar uma aventura e as participações."""

from __future__ import annotations

import asyncio
from uuid import UUID

import asyncpg
from discord import (
    ButtonStyle,
    Colour,
    Interaction,
    Member,
    Message,
    SelectOption,
    SeparatorSpacing,
    TextStyle,
    User,
    ui,
)

from core.logger import get_logger
from database.models import Adventure, Character, CharacterAdventure


_logger = get_logger("commands.Aventuras")


class RegisterCharacterSelect(ui.Select["CharacterRegistrationView"]):
    """Seleciona a ficha que receberá a aventura."""

    def __init__(self, view: CharacterRegistrationView) -> None:
        page_start = view.page * 25
        options = [
            SelectOption(
                label=f"{index}. {character.name or 'Personagem sem nome'}"[:100],
                value=str(character.id),
                description=f"XP atual: {character.xp}",
            )
            for index, character in enumerate(
                view.characters[page_start : page_start + 25],
                start=page_start + 1,
            )
            if character.id is not None
        ]
        super().__init__(placeholder="Selecione a ficha", options=options)

    async def callback(self, interaction: Interaction) -> None:
        assert isinstance(self.view, CharacterRegistrationView)
        registration = self.view
        if interaction.user.id != registration.user_id:
            await interaction.response.send_message(
                "Apenas quem abriu esta seleção pode usá-la.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        try:
            status = await registration.adventure_view.register_character(
                interaction.user,
                UUID(self.values[0]),
                registration.xp_award,
                registration.progression_award,
                registration.is_master,
            )
        except asyncpg.PostgresError:
            _logger.exception(
                "Failed to register adventure %s for user %s",
                registration.adventure_view.adventure.id,
                interaction.user.id,
            )
            await interaction.followup.send(
                "Não foi possível registrar a aventura no momento. Tente novamente.",
                ephemeral=True,
            )
            return

        messages = {
            "registered": "Aventura registrada na ficha e recompensas aplicadas.",
            "already_registered": "Sua participação nesta aventura já foi registrada.",
            "full": "O limite de participantes desta aventura já foi atingido.",
            "unavailable": "A ficha selecionada não está mais disponível.",
        }
        await interaction.followup.send(messages[status], ephemeral=True)


class RegistrationPageButton(ui.Button["CharacterRegistrationView"]):
    """Navega pelas páginas de fichas disponíveis."""

    def __init__(self, direction: int, disabled: bool) -> None:
        super().__init__(
            label="Anterior" if direction < 0 else "Próxima",
            style=ButtonStyle.secondary,
            disabled=disabled,
        )
        self.direction = direction

    async def callback(self, interaction: Interaction) -> None:
        assert isinstance(self.view, CharacterRegistrationView)
        registration = self.view
        if interaction.user.id != registration.user_id:
            await interaction.response.send_message(
                "Apenas quem abriu esta seleção pode usá-la.",
                ephemeral=True,
            )
            return
        registration.page += self.direction
        registration._render()
        await interaction.response.edit_message(view=registration)


class CharacterRegistrationView(ui.LayoutView):
    """Seleção privada de ficha para uma participação."""

    def __init__(
        self,
        adventure_view: AdventureParticipationView,
        user_id: int,
        characters: list[Character],
        xp_award: int,
        progression_award: int,
        is_master: bool,
    ) -> None:
        super().__init__(timeout=180)
        self.adventure_view = adventure_view
        self.user_id = user_id
        self.characters = characters
        self.xp_award = xp_award
        self.progression_award = progression_award
        self.is_master = is_master
        self.page = 0
        self._render()

    def _render(self) -> None:
        self.clear_items()
        page_count = (len(self.characters) + 24) // 25
        page_count = max(1, page_count)
        contents: list[ui.Item] = [
            ui.TextDisplay(
                f"### Escolha sua ficha\n"
                f"XP: **{self.xp_award}** · PA: **{self.progression_award}**"
            ),
            ui.ActionRow(RegisterCharacterSelect(self)),
        ]
        if page_count > 1:
            contents.append(
                ui.ActionRow(
                    RegistrationPageButton(
                        -1,
                        disabled=self.page == 0,
                    ),
                    RegistrationPageButton(
                        1,
                        disabled=self.page >= page_count - 1,
                    ),
                )
            )
        self.add_item(ui.Container(*contents, accent_colour=Colour.blurple()))


class MasterRewardModal(ui.Modal):
    """Permite ao mestre definir valores próprios para sua ficha."""

    def __init__(self, adventure_view: AdventureParticipationView) -> None:
        super().__init__(title="Registrar participação do mestre")
        self.adventure_view = adventure_view
        self.xp = ui.TextInput(
            label="XP para sua ficha",
            default=str(adventure_view.adventure.xp or 0),
            style=TextStyle.short,
            min_length=1,
            max_length=5,
        )
        self.progression = ui.TextInput(
            label="PA para sua conta",
            default=str(adventure_view.adventure.progression or 0),
            style=TextStyle.short,
            min_length=1,
            max_length=5,
        )
        self.add_item(self.xp)
        self.add_item(self.progression)

    async def on_submit(self, interaction: Interaction) -> None:
        if interaction.user.id != self.adventure_view.master_id:
            await interaction.response.send_message(
                "Apenas o mestre desta aventura pode usar este formulário.",
                ephemeral=True,
            )
            return
        try:
            xp_award = int(self.xp.value)
            progression_award = int(self.progression.value)
        except ValueError:
            await interaction.response.send_message(
                "XP e PA devem ser números inteiros.",
                ephemeral=True,
            )
            return
        if not (0 <= xp_award <= 32767 and 0 <= progression_award <= 32767):
            await interaction.response.send_message(
                "XP e PA devem estar entre 0 e 32767.",
                ephemeral=True,
            )
            return
        await self.adventure_view.open_character_selection(
            interaction,
            xp_award,
            progression_award,
            is_master=True,
        )


class AdventureButton(ui.Button["AdventureParticipationView"]):
    """Botão de participação ou de registro do mestre."""

    def __init__(self, is_master: bool, disabled: bool = False) -> None:
        super().__init__(
            label="Mestrei" if is_master else "Joguei",
            style=ButtonStyle.primary,
            disabled=disabled,
        )
        self.is_master = is_master

    async def callback(self, interaction: Interaction) -> None:
        assert isinstance(self.view, AdventureParticipationView)
        await self.view.handle_join(interaction, self.is_master)


class AdventureParticipationView(ui.LayoutView):
    """Anúncio V2 com registro automático de participação e histórico."""

    def __init__(
        self,
        pool: asyncpg.Pool,
        adventure: Adventure,
        master: User | Member,
        participant_limit: int,
    ) -> None:
        super().__init__(timeout=86400)
        self.pool = pool
        self.adventure = adventure
        self.master_id = master.id
        self.master_name = master.display_name
        self.participant_limit = participant_limit
        self.participants: dict[int, str] = {}
        self.master_registered = False
        self.message: Message | None = None
        self.registration_lock = asyncio.Lock()
        self._render()

    async def handle_join(
        self,
        interaction: Interaction,
        is_master: bool,
    ) -> None:
        if is_master:
            if interaction.user.id != self.master_id:
                await interaction.response.send_message(
                    "Apenas quem criou a aventura pode registrar como mestre.",
                    ephemeral=True,
                )
                return
            if self.master_registered:
                await interaction.response.send_message(
                    "Sua participação como mestre já foi registrada.",
                    ephemeral=True,
                )
                return
            await interaction.response.send_modal(MasterRewardModal(self))
            return

        if interaction.user.id == self.master_id:
            await interaction.response.send_message(
                "Como mestre, use o botão **Mestrei**.",
                ephemeral=True,
            )
            return
        if interaction.user.id in self.participants:
            await interaction.response.send_message(
                "Sua participação nesta aventura já foi registrada.",
                ephemeral=True,
            )
            return
        if len(self.participants) >= self.participant_limit:
            await interaction.response.send_message(
                "O limite de participantes desta aventura já foi atingido.",
                ephemeral=True,
            )
            return

        await self.open_character_selection(
            interaction,
            self.adventure.xp or 0,
            self.adventure.progression or 0,
            is_master=False,
        )

    async def open_character_selection(
        self,
        interaction: Interaction,
        xp_award: int,
        progression_award: int,
        is_master: bool,
    ) -> None:
        user_id = interaction.user.id
        if is_master:
            if self.master_registered:
                await interaction.response.send_message(
                    "Sua participação como mestre já foi registrada.",
                    ephemeral=True,
                )
                return
        elif (
            user_id == self.master_id
            or user_id in self.participants
            or len(self.participants) >= self.participant_limit
        ):
            await interaction.response.send_message(
                "Sua participação já foi registrada ou o limite foi atingido.",
                ephemeral=True,
            )
            return

        characters = await Character.get_by_owner(
            self.pool,
            str(user_id),
        )
        if not characters:
            await interaction.response.send_message(
                "Você ainda não possui fichas para registrar nesta aventura.",
                ephemeral=True,
            )
            return

        registration_view = CharacterRegistrationView(
            self,
            user_id,
            characters,
            xp_award,
            progression_award,
            is_master,
        )
        await interaction.response.send_message(
            view=registration_view,
            ephemeral=True,
        )

    async def register_character(
        self,
        user: User | Member,
        char_id: UUID,
        xp_award: int,
        progression_award: int,
        is_master: bool,
    ) -> str:
        async with self.registration_lock:
            if is_master:
                if user.id != self.master_id or self.master_registered:
                    return "already_registered"
            else:
                if user.id in self.participants:
                    return "already_registered"
                if len(self.participants) >= self.participant_limit:
                    return "full"

            if self.adventure.id is None:
                raise RuntimeError("The adventure must be saved before registration.")

            base_xp = self.adventure.xp or 0
            base_progression = self.adventure.progression or 0
            registered = await CharacterAdventure.register_participation(
                self.pool,
                char_id=char_id,
                user_id=str(user.id),
                adventure_id=self.adventure.id,
                xp_award=xp_award,
                progression_award=progression_award,
                extra_xp=xp_award - base_xp,
                extra_progression=progression_award - base_progression,
                progression_description=(
                    f"Aventura: {self.adventure.name or 'Sem título'}"
                ),
            )
            if not registered:
                return "unavailable"

            if is_master:
                self.master_registered = True
            else:
                self.participants[user.id] = user.display_name
            await self.refresh_message()
            return "registered"

    async def refresh_message(self) -> None:
        if self.message is None:
            return
        self._render()
        await self.message.edit(
            content=None,
            embeds=[],
            attachments=[],
            view=self,
        )

    def _render(self) -> None:
        self.clear_items()
        title = self.adventure.name or "Aventura"
        adventure_type = (self.adventure.adventure_type or "").title()
        description = self.adventure.description or "Sem descrição."
        rewards = self.adventure.rewards or "Não informadas."
        participants = (
            "\n".join(f"• {name}" for name in list(self.participants.values())[:20])
            or "Ainda não há participantes registrados."
        )
        if len(self.participants) > 20:
            participants += f"\n• e mais {len(self.participants) - 20} participante(s)"

        self.add_item(
            ui.Container(
                ui.TextDisplay(f"## {adventure_type}: {title}"),
                ui.TextDisplay(description),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.TextDisplay(
                    f"**Mestre:** {self.master_name}\n"
                    f"**Recompensas:** {rewards}\n"
                    f"**XP:** {self.adventure.xp or 0} · "
                    f"**PA:** {self.adventure.progression or 0}"
                ),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.TextDisplay(
                    f"### Participantes "
                    f"({len(self.participants)}/{self.participant_limit})\n"
                    f"{participants}"
                ),
                ui.ActionRow(
                    AdventureButton(
                        is_master=False,
                        disabled=len(self.participants) >= self.participant_limit,
                    ),
                    AdventureButton(
                        is_master=True,
                        disabled=self.master_registered,
                    ),
                ),
                accent_colour=Colour.blurple(),
            )
        )
