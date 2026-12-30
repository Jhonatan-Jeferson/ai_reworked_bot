"""Formulários de criação, edição, progressão e banco dos personagens."""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from discord import Interaction, ui
from discord.abc import Messageable

from core.logger import get_logger
from database.models import Character

from ...bank import (
    format_currency,
    format_transaction_receipt,
    parse_balance,
    parse_currency,
)
from .progress_modal import ProgressModal

if TYPE_CHECKING:
    from ..character_manager import CharacterManagerView


class CreateCharacterModal(ui.Modal):
    """Formulário de criação de personagem."""

    def __init__(self, manager: CharacterManagerView) -> None:
        super().__init__(title="Criar personagem")
        self.manager = manager
        self.name = ui.TextInput(label="Nome", min_length=1, max_length=100)
        self.character_class = ui.TextInput(
            label="Classe",
            required=False,
            max_length=50,
        )
        self.specie = ui.TextInput(label="Espécie", required=False, max_length=100)
        self.image = ui.TextInput(
            label="URL da imagem (opcional)",
            required=False,
            max_length=500,
        )
        self.add_item(self.name)
        self.add_item(self.character_class)
        self.add_item(self.specie)
        self.add_item(self.image)

    async def on_submit(self, interaction: Interaction) -> None:
        manager = self.manager
        if interaction.user.id != manager.owner_id:
            await interaction.response.send_message(
                "Apenas o dono da conta pode criar personagens.",
                ephemeral=True,
            )
            return

        name = self.name.value.strip()
        if not name:
            await interaction.response.send_message(
                "O nome do personagem não pode ficar vazio.",
                ephemeral=True,
            )
            return

        character = Character(
            pool=manager.pool,
            owner=manager.account.id,
            name=name,
            character_class=self.character_class.value.strip() or None,
            specie=self.specie.value.strip() or None,
            image=self.image.value.strip() or None,
            money="0",
        )
        await character.save()
        manager.characters.append(character)
        manager.characters.sort(
            key=lambda item: (
                item.created_at or date.min,
                item.id.int if item.id is not None else -1,
            )
        )
        manager.selected_id = character.id
        selected_index = next(
            index
            for index, item in enumerate(manager.characters)
            if item.id == character.id
        )
        manager.current_page = selected_index // 25
        manager._render()
        await interaction.response.send_message(
            "Personagem criado.",
            ephemeral=True,
        )
        await manager.refresh_panel()


class EditCharacterModal(ui.Modal):
    """Formulário de edição dos dados do personagem."""

    def __init__(
        self,
        manager: CharacterManagerView,
        character: Character,
    ) -> None:
        super().__init__(title="Editar personagem")
        self.manager = manager
        self.character = character
        self.name = ui.TextInput(
            label="Nome",
            default=character.name or "",
            min_length=1,
            max_length=100,
        )
        self.character_class = ui.TextInput(
            label="Classe",
            default=character.character_class or "",
            required=False,
            max_length=50,
        )
        self.specie = ui.TextInput(
            label="Espécie",
            default=character.specie or "",
            required=False,
            max_length=100,
        )
        self.image = ui.TextInput(
            label="URL da imagem (opcional)",
            default=character.image or "",
            required=False,
            max_length=500,
        )
        self.add_item(self.name)
        self.add_item(self.character_class)
        self.add_item(self.specie)
        self.add_item(self.image)

    async def on_submit(self, interaction: Interaction) -> None:
        if interaction.user.id != self.manager.owner_id:
            await interaction.response.send_message(
                "Apenas o dono da conta pode editar personagens.",
                ephemeral=True,
            )
            return

        name = self.name.value.strip()
        if not name:
            await interaction.response.send_message(
                "O nome do personagem não pode ficar vazio.",
                ephemeral=True,
            )
            return

        updated_fields = (
            name,
            self.character_class.value.strip() or None,
            self.specie.value.strip() or None,
            self.image.value.strip() or None,
        )
        if not await self.character.update_profile(
            *updated_fields,
        ):
            await interaction.response.send_message(
                "Este personagem não está mais disponível.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            "Personagem atualizado.",
            ephemeral=True,
        )
        await self.manager.refresh_panel()


class XpModal(ui.Modal):
    """Formulário para ajustar a experiência do personagem."""

    def __init__(
        self,
        manager: CharacterManagerView,
        character: Character,
    ) -> None:
        super().__init__(title="Atualizar experiência")
        self.manager = manager
        self.character = character
        self.amount = ui.TextInput(
            label="XP a adicionar (negativo para remover)",
            placeholder="Ex.: 3 ou -2",
            min_length=1,
            max_length=8,
        )
        self.description = ui.TextInput(
            label="Descrição do lançamento",
            placeholder="Ex.: ajuste retroativo de XP",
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
        if interaction.user.id != self.manager.owner_id:
            await interaction.response.send_message(
                "Apenas o dono da conta pode atualizar a experiência.",
                ephemeral=True,
            )
            return

        try:
            change = int(self.amount.value)
        except ValueError:
            await interaction.response.send_message(
                "Informe uma quantidade inteira de XP.",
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

        if not await self.character.update_xp(
            change,
            description,
            created_at,
        ):
            await interaction.response.send_message(
                "O personagem não está disponível ou a XP ficaria fora do limite.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f"Experiência atualizada: **{self.character.xp} XP**.",
            ephemeral=True,
        )
        await self.manager.refresh_panel()


class BankAmountModal(ui.Modal):
    """Formulário para depositar ou sacar valores do personagem."""

    def __init__(
        self,
        manager: CharacterManagerView,
        character: Character,
        transaction_type: str,
    ) -> None:
        super().__init__(
            title="Depositar" if transaction_type == "deposito" else "Sacar"
        )
        self.manager = manager
        self.character = character
        self.transaction_type = transaction_type
        self.logger = get_logger("commands.Ficha")
        self.amount = ui.TextInput(
            label="Valor (ex.: 2pp3gp5sp)",
            placeholder="Use pp, gp, sp e/ou cp",
            min_length=3,
            max_length=40,
        )
        self.add_item(self.amount)

    async def on_submit(self, interaction: Interaction) -> None:
        if interaction.user.id != self.manager.owner_id:
            await interaction.response.send_message(
                "Apenas o dono da conta pode movimentar o banco.",
                ephemeral=True,
            )
            return

        amount = parse_currency(self.amount.value)
        if amount is None:
            await interaction.response.send_message(
                "Informe um valor positivo no formato `2pp3gp5sp`.",
                ephemeral=True,
            )
            return
        if self.character.id is None:
            await interaction.response.send_message(
                "Não foi possível identificar este personagem.",
                ephemeral=True,
            )
            return

        balance = parse_balance(self.character.money)
        if balance is None:
            await interaction.response.send_message(
                "O saldo armazenado é inválido; a transação não foi realizada.",
                ephemeral=True,
            )
            return

        new_balance = (
            balance + amount
            if self.transaction_type == "deposito"
            else balance - amount
        )
        if new_balance < 0:
            await interaction.response.send_message(
                "O personagem não possui saldo suficiente.",
                ephemeral=True,
            )
            return

        channel = interaction.channel
        if not isinstance(channel, Messageable):
            await interaction.response.send_message(
                "Não foi possível enviar o comprovante neste canal.",
                ephemeral=True,
            )
            return

        receipt = await channel.send(
            format_transaction_receipt(
                self.transaction_type,
                self.amount.value,
                self.character.name or "Personagem",
                interaction.user.mention,
            )
        )
        updated = False
        try:
            updated = await self.character.update_money(
                str(new_balance),
                self.transaction_type,
                amount,
                receipt.jump_url,
            )
        finally:
            if not updated:
                await receipt.delete()
        if not updated:
            await interaction.response.send_message(
                "O personagem ou o saldo mudou durante a operação; tente novamente.",
                ephemeral=True,
            )
            return

        action = "deposit" if self.transaction_type == "deposito" else "withdraw"
        self.logger.info(
            "User[%s] %s %s Character[%s] (id=%s)",
            interaction.user.id,
            action,
            format_currency(amount),
            self.character.name or "Personagem sem nome",
            self.character.id,
        )
        await interaction.response.send_message(
            f"Transação realizada. Saldo: **{format_currency(new_balance)}**.",
            ephemeral=True,
        )
        await self.manager.refresh_panel()
