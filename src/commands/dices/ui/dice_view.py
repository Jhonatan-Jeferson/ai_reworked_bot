from discord import Colour, Member, SeparatorSpacing, User, ui

THUMBNAIL_URL = (
    "https://images-ext-2.discordapp.net/external/"
    "adHD1R3w_0h_2RU7OvOF86WchHy9qB6MDLAlRMo7JE8/"
    "https/i.pinimg.com/564x/a0/4e/64/a04e6464a74c49d14135bed89e09f5fa.jpg"
)


class DiceRollView(ui.LayoutView):
    def __init__(self, author: User | Member, title: str, expression: str, body: str) -> None:
        super().__init__(timeout=None)

        heading = f"### 🎲 {title}" if title else "### 🎲 Rolagem de Dados"
        self.add_item(
            ui.Container(
                ui.Section(
                    ui.TextDisplay(heading),
                    ui.TextDisplay(f"{author.mention}\n**{expression}**"),
                    accessory=ui.Thumbnail(THUMBNAIL_URL),
                ),
                ui.Separator(visible=True, spacing=SeparatorSpacing.small),
                ui.TextDisplay(body),
                accent_colour=Colour.blurple(),
            )
        )
