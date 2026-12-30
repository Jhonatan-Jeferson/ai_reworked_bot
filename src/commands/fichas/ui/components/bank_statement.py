"""Visualização paginada do extrato bancário em Components V2."""

from __future__ import annotations

from datetime import date

from discord import ButtonStyle, Colour, Interaction, SelectOption, ui

from database.models import BankTransaction, Character

from ...bank import format_currency


_PAGE_SIZE = 9


class _StatementGroupingSelect(ui.Select["BankStatementView"]):
    def __init__(self, statement_view: BankStatementView) -> None:
        super().__init__(
            placeholder="Agrupar extrato",
            options=[
                SelectOption(
                    label="Por dia",
                    value="day",
                    default=statement_view.grouping == "day",
                ),
                SelectOption(
                    label="Por mês",
                    value="month",
                    default=statement_view.grouping == "month",
                ),
            ],
        )
        self.statement_view = statement_view

    async def callback(self, interaction: Interaction) -> None:
        view = self.statement_view
        if interaction.user.id != view.owner_id:
            await interaction.response.send_message(
                "Apenas quem abriu este extrato pode alterar o agrupamento.",
                ephemeral=True,
            )
            return
        view.grouping = "month" if self.values[0] == "month" else "day"
        view.page = 0
        view._render()
        await interaction.response.edit_message(view=view)


class _StatementPageButton(ui.Button):
    def __init__(self, view: BankStatementView, direction: int) -> None:
        page_count = max(1, (len(view.transactions) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        super().__init__(
            label="Anterior" if direction < 0 else "Próxima",
            style=ButtonStyle.secondary,
            disabled=(view.page == 0 if direction < 0 else view.page >= page_count - 1),
        )
        self.statement_view = view
        self.direction = direction

    async def callback(self, interaction: Interaction) -> None:
        if interaction.user.id != self.statement_view.owner_id:
            await interaction.response.send_message(
                "Apenas quem abriu este extrato pode navegar por ele.",
                ephemeral=True,
            )
            return
        self.statement_view.page += self.direction
        self.statement_view._render()
        await interaction.response.edit_message(view=self.statement_view)


class BankStatementView(ui.LayoutView):
    """Exibe as movimentações bancárias, nove por página."""

    def __init__(
        self,
        character: Character,
        transactions: list[BankTransaction],
        owner_id: int,
    ) -> None:
        super().__init__(timeout=120)
        self.character = character
        self.transactions = transactions
        self.owner_id = owner_id
        self.grouping = "day"
        self.page = 0
        self._render()

    def _render(self) -> None:
        self.clear_items()
        page_count = max(
            1,
            (len(self.transactions) + _PAGE_SIZE - 1) // _PAGE_SIZE,
        )
        start = self.page * _PAGE_SIZE
        page_transactions = self.transactions[start : start + _PAGE_SIZE]
        groups: dict[date | None, list[BankTransaction]] = {}
        for item in page_transactions:
            transaction_date = (
                item.created_at.date() if item.created_at is not None else None
            )
            group_date = (
                transaction_date.replace(day=1)
                if transaction_date is not None and self.grouping == "month"
                else transaction_date
            )
            groups.setdefault(group_date, []).append(item)

        sections: list[str] = []
        for group_date, items in groups.items():
            if group_date is None:
                date_text = "Data desconhecida"
            elif self.grouping == "month":
                date_text = group_date.strftime("%m/%Y")
            else:
                date_text = group_date.strftime("%d/%m/%Y")
            entries: list[str] = []
            for item in items:
                transaction_type = {
                    "deposito": "Depositado",
                    "saque": "Sacado",
                }.get(item.transaction_type.lower(), item.transaction_type.title())
                entry = f"- {transaction_type} {format_currency(item.amount or 0)}"
                if item.message_url:
                    entry += f" · [Comprovante]({item.message_url})"
                entries.append(entry)
            sections.append(f"**{date_text}**\n" + "\n".join(entries))
        description = "\n\n".join(sections) or "Nenhuma transação registrada."
        contents: list[ui.Item] = [
            ui.TextDisplay(
                f"### Extrato de {self.character.name or 'Personagem'}"
            ),
            ui.ActionRow(_StatementGroupingSelect(self)),
            ui.TextDisplay(description),
        ]
        if page_count > 1:
            contents.append(
                ui.ActionRow(
                    _StatementPageButton(self, -1),
                    _StatementPageButton(self, 1),
                )
            )
        self.add_item(ui.Container(*contents, accent_colour=Colour.gold()))
