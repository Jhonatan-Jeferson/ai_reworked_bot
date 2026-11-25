from discord import Message
from discord.ext.commands import GroupCog

from .dice import roll_expression, starts_with_dice
from .ui import DiceRollView

class Dices(GroupCog):
    def __init__(self, client) -> None:
        self.client = client

    @GroupCog.listener("on_message")
    async def dice_roll(self, msg: Message):
        if msg.author.bot: return
        content = msg.content.strip()
        if not starts_with_dice(content): return
        result = roll_expression(content)
        if not result: return
        title, expression, body = result
        await msg.channel.send(view=DiceRollView(msg.author, title, expression, body))
        await msg.delete()
