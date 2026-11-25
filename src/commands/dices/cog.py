from discord.ext.commands import GroupCog
from discord import Message

import re

class Dices(GroupCog):
    def __init__(self, client) -> None:
        self.client = client

    @GroupCog.listener('on_message')
    async def dice_roll(self, msg: Message):
        if (msg.author.bot): return
        dice_expression = re.compile(r'([+-]?)\s*(\d+d\d+|\d+|d\d+)', re.IGNORECASE)
        if not (bool(dice_expression.match(msg.content.strip(), endpos=7))): return
        matches = dice_expression.search(msg.content)
