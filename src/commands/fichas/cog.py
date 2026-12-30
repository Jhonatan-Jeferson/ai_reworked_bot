"""Comandos de gerenciamento de personagens."""

from urllib.parse import urlsplit

import asyncpg
from discord import Interaction, Member, app_commands
from discord.ext.commands import (
    AutoShardedBot,
    BadArgument,
    Context,
    Converter,
    Greedy,
    GroupCog,
    hybrid_command,
)

from core.logger import get_logger
from database.models import Character, User

from .bank import (
    format_currency,
    format_transaction_receipt,
    parse_balance,
    parse_currency,
)
from .ui import AdminProfileView, CharacterManagerView


class CurrencyPartConverter(Converter):
    """Valida cada parte de uma quantia para permitir espaços no comando prefixado."""

    async def convert(self, ctx: Context, argument: str) -> str:
        if parse_currency(argument) is None:
            raise BadArgument("Parte de quantia inválida.")
        return argument


class FichasCog(GroupCog, group_name="fichas"):
    """Comandos para gerenciar personagens, progresso e banco."""

    def __init__(
        self,
        client: AutoShardedBot,
        pool: asyncpg.Pool,
    ) -> None:
        super().__init__()
        self.client = client
        self.pool = pool
        self.logger = get_logger("commands.Ficha")

    async def _owned_character(
        self,
        ctx: Context,
        number: int,
    ) -> Character | None:
        """Resolve a posição do personagem na lista ordenada do autor."""
        if number < 1:
            await ctx.reply("Informe o número da ficha a partir de 1.")
            return None

        character = await Character.get_by_owner_and_position(
            self.pool,
            str(ctx.author.id),
            number,
        )
        if character is None:
            await ctx.reply(
                "Não há ficha nessa posição. Confira a numeração no painel "
                "de gerenciamento."
            )
        return character

    @staticmethod
    def _valid_image_url(value: str) -> bool:
        try:
            parsed = urlsplit(value)
        except ValueError:
            return False
        return parsed.scheme == "https" and bool(parsed.netloc)

    async def _move_money(
        self,
        ctx: Context,
        character_number: int,
        value: str,
        transaction_type: str,
    ) -> None:
        amount = parse_currency(value)
        if amount is None:
            await ctx.reply(
                "Informe um valor positivo usando `pp`, `gp`, `sp` ou `cp` "
                "(ex.: `10cp 5sp` ou `2pp3gp5sp`)."
            )
            return

        character = await self._owned_character(ctx, character_number)
        if character is None:
            return
        if character.id is None:
            await ctx.reply("Não foi possível identificar este personagem.")
            return

        balance = parse_balance(character.money)
        if balance is None:
            await ctx.reply(
                "O saldo armazenado é inválido; a transação não foi realizada."
            )
            return

        new_balance = (
            balance + amount
            if transaction_type == "deposito"
            else balance - amount
        )
        if new_balance < 0:
            await ctx.reply("O personagem não possui saldo suficiente.")
            return

        receipt = await ctx.send(
            format_transaction_receipt(
                transaction_type,
                value,
                character.name or "Personagem",
                ctx.author.mention,
            )
        )
        updated = False
        try:
            updated = await character.update_money(
                str(new_balance),
                transaction_type,
                amount,
                receipt.jump_url,
            )
        finally:
            if not updated:
                await receipt.delete()
        if not updated:
            await ctx.reply(
                "O personagem ou o saldo mudou durante a operação; tente novamente."
            )
            return

        action = "deposit" if transaction_type == "deposito" else "withdraw"
        self.logger.info(
            "User[%s] %s %s Character[%s] (id=%s)",
            ctx.author.id,
            action,
            format_currency(amount),
            character.name or "Personagem sem nome",
            character.id,
        )
        await ctx.reply(
            f"{'Depósito' if transaction_type == 'deposito' else 'Saque'} "
            f"realizado. Saldo: **{format_currency(new_balance)}**."
        )

    @hybrid_command(
        name="gerenciar",
        description="Abre a interface para gerenciar suas fichas",
    )
    async def manage(self, ctx: Context) -> None:
        """Abre o painel pessoal de gerenciamento de fichas."""
        author = ctx.author
        account_id = str(author.id)
        account = await User.get_by_id(self.pool, account_id)

        characters = await Character.get_by_owner(self.pool, account_id)
        view = CharacterManagerView(
            self.pool,
            account,
            author,
            characters,
        )
        message = await ctx.reply(
            view=view,
        )
        view.panel_message = message

    @app_commands.command(
        name="consultar",
        description="Consulta o perfil e as fichas de um membro",
    )
    @app_commands.guild_only()
    @app_commands.describe(usuario="Membro a consultar")
    async def consult_profile(
        self,
        interaction: Interaction,
        usuario: Member,
    ) -> None:
        """Permite a administradores consultar perfil, ficha e históricos."""
        if (
            not isinstance(interaction.user, Member)
            or not interaction.user.guild_permissions.administrator
        ):
            await interaction.response.send_message(
                "Apenas administradores do servidor podem consultar outros perfis.",
                ephemeral=True,
            )
            return

        account_id = str(usuario.id)
        account = await User.get_by_id(self.pool, account_id)
        characters = await Character.get_by_owner(self.pool, account_id)
        await interaction.response.send_message(
            view=AdminProfileView(
                self.pool,
                account,
                usuario.display_name,
                characters,
                interaction.user.id,
            ),
            ephemeral=True,
        )

    @hybrid_command(
        name="criar",
        description="Cria um personagem diretamente",
    )
    @app_commands.describe(
        nome="Nome do personagem",
        classe="Classe do personagem (opcional)",
        especie="Espécie do personagem (opcional)",
        imagem="URL HTTPS da imagem (opcional)",
    )
    async def create_character(
        self,
        ctx: Context,
        nome: str,
        classe: str | None = None,
        especie: str | None = None,
        imagem: str | None = None,
    ) -> None:
        """Cria diretamente uma ficha para o autor do comando."""
        name = nome.strip()
        character_class = classe.strip() if classe else ""
        character_specie = especie.strip() if especie else ""
        image_url = imagem.strip() if imagem else ""
        if not name or len(name) > 100:
            await ctx.reply("O nome deve ter entre 1 e 100 caracteres.")
            return
        if len(character_class) > 50 or len(character_specie) > 100:
            await ctx.reply(
                "A classe pode ter até 50 caracteres e a espécie até 100."
            )
            return
        if len(image_url) > 500 or (
            image_url and not self._valid_image_url(image_url)
        ):
            await ctx.reply(
                "A imagem deve ser uma URL HTTPS válida com até 500 caracteres."
            )
            return

        owner_id = str(ctx.author.id)
        character = Character(
            pool=self.pool,
            owner=owner_id,
            name=name,
            character_class=character_class or None,
            specie=character_specie or None,
            image=image_url or None,
            money="0",
        )
        await character.save()
        await ctx.reply(
            f"Personagem **{name}** criado."
        )

    @hybrid_command(
        name="depositar",
        aliases=['d', 'deposit'],
        description="Deposita dinheiro em um personagem",
    )
    @app_commands.describe(
        personagem="Número da ficha na ordem de criação (começa em 1)",
        quantia="Valor a depositar (ex.: 10cp 5sp)",
    )
    async def deposit(
        self,
        ctx: Context,
        personagem: int,
        quantia: Greedy[CurrencyPartConverter],
    ) -> None:
        """Deposita dinheiro em um personagem do autor."""
        await self._move_money(
            ctx, personagem, " ".join(str(part) for part in quantia), "deposito"
        )

    @hybrid_command(
        name="sacar",
        aliases=['pix'],
        description="Saca dinheiro de um personagem",
    )
    @app_commands.describe(
        personagem="Número da ficha na ordem de criação (começa em 1)",
        quantia="Valor a sacar (ex.: 10cp 5sp)",
    )
    async def withdraw(
        self,
        ctx: Context,
        personagem: int,
        quantia: Greedy[CurrencyPartConverter],
    ) -> None:
        """Saca dinheiro de um personagem do autor."""
        await self._move_money(
            ctx, personagem, " ".join(str(part) for part in quantia), "saque"
        )

    @hybrid_command(
        name="excluir",
        description="Exclui um personagem",
    )
    @app_commands.describe(
        personagem="Número da ficha na ordem de criação (começa em 1)"
    )
    async def delete_character(self, ctx: Context, personagem: int) -> None:
        """Exclui diretamente um personagem pertencente ao autor."""
        character = await self._owned_character(ctx, personagem)
        if character is None:
            return
        if not await character.delete():
            await ctx.reply("Este personagem não está mais disponível.")
            return
        await ctx.reply(f"Personagem **{character.name}** excluído.")

    @hybrid_command(
        name="imagem",
        description="Troca a imagem de um personagem",
    )
    @app_commands.describe(
        personagem="Número da ficha na ordem de criação (começa em 1)",
        url="URL HTTPS da nova imagem",
    )
    async def change_image(
        self,
        ctx: Context,
        personagem: int,
        url: str,
    ) -> None:
        """Atualiza a imagem de um personagem pertencente ao autor."""
        image_url = url.strip()
        if len(image_url) > 500 or not self._valid_image_url(image_url):
            await ctx.reply(
                "Informe uma URL HTTPS válida com até 500 caracteres."
            )
            return

        character = await self._owned_character(ctx, personagem)
        if character is None:
            return
        if character.id is None:
            await ctx.reply("Não foi possível identificar este personagem.")
            return

        if not await character.update_image(image_url):
            await ctx.reply("Este personagem não está mais disponível.")
            return
        await ctx.reply(f"Imagem do personagem **{character.name}** atualizada.")
