"""Views paginadas para históricos de aventuras e progresso."""

from __future__ import annotations

from datetime import date

import asyncpg
from discord import ButtonStyle, Colour, Interaction, SelectOption, ui


_PAGE_SIZE = 8


class _AdventureHistoryGroupingSelect(
    ui.Select["CharacterAdventureHistoryView"]
):
    def __init__(self, history_view: CharacterAdventureHistoryView) -> None:
        super().__init__(
            placeholder="Agrupar histórico",
            options=[
                SelectOption(
                    label="Por dia",
                    value="day",
                    default=history_view.grouping == "day",
                ),
                SelectOption(
                    label="Por mês",
                    value="month",
                    default=history_view.grouping == "month",
                ),
            ],
        )
        self.history_view = history_view

    async def callback(self, interaction: Interaction) -> None:
        view = self.history_view
        if interaction.user.id != view.owner_id:
            await interaction.response.send_message(
                "Apenas quem abriu este histórico pode alterar o agrupamento.",
                ephemeral=True,
            )
            return
        view.grouping = "month" if self.values[0] == "month" else "day"
        view.page = 0
        view._render()
        await interaction.response.edit_message(view=view)


class _HistoryPageButton(ui.Button):
    def __init__(
        self,
        view: CharacterAdventureHistoryView | UserProgressHistoryView,
        direction: int,
    ) -> None:
        page_count = max(1, (len(view.records) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        super().__init__(
            label="Anterior" if direction < 0 else "Próxima",
            style=ButtonStyle.secondary,
            disabled=(view.page == 0 if direction < 0 else view.page >= page_count - 1),
        )
        self.history_view = view
        self.direction = direction

    async def callback(self, interaction: Interaction) -> None:
        if interaction.user.id != self.history_view.owner_id:
            await interaction.response.send_message(
                "Apenas quem abriu este histórico pode navegar por ele.",
                ephemeral=True,
            )
            return
        self.history_view.page += self.direction
        self.history_view._render()
        await interaction.response.edit_message(view=self.history_view)


class CharacterAdventureHistoryView(ui.LayoutView):
    """Exibe o histórico de aventuras de uma ficha."""

    def __init__(
        self,
        character_name: str,
        records: list[asyncpg.Record],
        owner_id: int,
    ) -> None:
        super().__init__(timeout=180)
        self.character_name = character_name
        self.records = records
        self.owner_id = owner_id
        self.grouping = "day"
        self.page = 0
        self._render()

    def _render(self) -> None:
        self.clear_items()
        page_count = max(1, (len(self.records) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        start = self.page * _PAGE_SIZE
        page_records = self.records[start : start + _PAGE_SIZE]
        groups: dict[date | None, list[asyncpg.Record]] = {}
        for record in page_records:
            adventure_date: date | None = record["adventure_date"]
            record_date = adventure_date or record["created_at"]
            group_date = (
                record_date.replace(day=1)
                if record_date is not None and self.grouping == "month"
                else record_date
            )
            groups.setdefault(group_date, []).append(record)

        sections: list[str] = []
        for group_date, records in groups.items():
            if group_date is None:
                date_text = "Data desconhecida"
            elif self.grouping == "month":
                date_text = group_date.strftime("%m/%Y")
            else:
                date_text = group_date.strftime("%d/%m/%Y")
            entries: list[str] = []
            for record in records:
                if record["adventure_id"] is None:
                    entry_description = (
                        record["entry_description"] or "Sem descrição"
                    )
                    entries.append(
                        f"- Registro avulso · {record['awarded_xp']:+} XP — "
                        f"{entry_description}"
                    )
                    continue

                master_id = record["master_id"]
                master_text = f" · Mestre: <@{master_id}>" if master_id else ""
                bonus = record["extra_xp"] or 0
                bonus_text = f" ({bonus:+} extra)" if bonus else ""
                entries.append(
                    f"- **{record['name'] or 'Aventura sem título'}** · "
                    f"{(record['adventure_type'] or 'Aventura').title()} · "
                    f"{record['awarded_xp']} XP{bonus_text}{master_text}"
                )
            sections.append(f"**{date_text}**\n" + "\n".join(entries))

        description = "\n\n".join(sections) or "Nenhuma aventura registrada."
        contents: list[ui.Item] = [
            ui.TextDisplay(
                f"### Histórico de {self.character_name}"
            ),
            ui.ActionRow(_AdventureHistoryGroupingSelect(self)),
            ui.TextDisplay(description),
        ]
        if page_count > 1:
            contents.append(
                ui.ActionRow(
                    _HistoryPageButton(self, -1),
                    _HistoryPageButton(self, 1),
                )
            )
        self.add_item(ui.Container(*contents, accent_colour=Colour.blurple()))


class UserProgressHistoryView(ui.LayoutView):
    """Exibe os lançamentos de PA, incluindo ajustes manuais retroativos."""

    def __init__(
        self,
        owner_name: str,
        records: list[asyncpg.Record],
        owner_id: int,
    ) -> None:
        super().__init__(timeout=180)
        self.owner_name = owner_name
        self.records = records
        self.owner_id = owner_id
        self.page = 0
        self._render()

    def _render(self) -> None:
        self.clear_items()
        page_count = max(1, (len(self.records) + _PAGE_SIZE - 1) // _PAGE_SIZE)
        start = self.page * _PAGE_SIZE
        lines = []
        for record in self.records[start : start + _PAGE_SIZE]:
            created_at: date | None = record["created_at"]
            amount = record["amount"]
            date_text = (
                created_at.strftime("%d/%m/%Y")
                if created_at is not None
                else "data desconhecida"
            )
            entry_type = (
                "Registro avulso"
                if record["adventure_id"] is None
                else record["adventure_name"] or "Aventura"
            )
            lines.append(
                f"**{date_text} — {entry_type}** · {amount:+} PA\n"
                f"{record['description']}"
            )

        description = "\n\n".join(lines) or "Nenhum lançamento de PA registrado."
        contents: list[ui.Item] = [
            ui.TextDisplay(f"### Histórico de PA — {self.owner_name}\n\n{description}")
        ]
        if page_count > 1:
            contents.append(
                ui.ActionRow(
                    _HistoryPageButton(self, -1),
                    _HistoryPageButton(self, 1),
                )
            )
        self.add_item(ui.Container(*contents, accent_colour=Colour.blurple()))
