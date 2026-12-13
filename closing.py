"""The bot is closing because petsuniverse.org no longer allows API access. Until CLOSE_AT it posts
nothing by itself. Commands still work from saved data; those that would set up new posts answer
with the notice."""
from datetime import datetime, timezone

import discord

import db
import replies


CLOSE_AT = int(datetime(2026, 12, 13, 23, 0, tzinfo=timezone.utc).timestamp())  # 00:00 in Sweden

TEXT = ("📢 **PetUniverse Tracker is closing**\n"
        "petsuniverse.org no longer allows API access, so the bot can't read new stats and won't continue.\n"
        f"It will be closed <t:{CLOSE_AT}:f> (<t:{CLOSE_AT}:R>).\n"
        "You can see all the stats on the website now: https://petsuniverse.org/clans\n"
        "Thank you for using the bot! 🐝")


# commands that only make sense if the bot would still post by itself
NO_MORE = {"war add", "war trend", "rubies add-clan", "rubies add-player", "rubies every",
           "hatches add-clan", "hatches add-player", "link"}


def setup(bot):
    async def answer(i: discord.Interaction):
        """Runs before every command and autocomplete: True lets it run."""
        name = i.command.qualified_name if i.command else ""
        if i.type is discord.InteractionType.autocomplete or name not in NO_MORE:
            return True
        await i.response.send_message(TEXT, ephemeral=True)
        db.log_cmd(i.guild_id or 0, i.channel_id or 0, i.user.id, str(i.user),
                   "/" + name, "", True,
                   replies.take(i.token) or "📢 shutdown notice")
        return False

    bot.tree.interaction_check = answer
