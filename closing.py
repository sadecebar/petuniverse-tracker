"""The bot is closing because petsuniverse.org no longer allows API access. Until CLOSE_AT it only
says so: one notice per channel, never repeated, and as the answer to any command.
It asks the website for nothing."""
import logging
from datetime import datetime, timezone

import discord

import db
import replies

log = logging.getLogger("closing")

CLOSE_AT = int(datetime(2026, 12, 13, 23, 0, tzinfo=timezone.utc).timestamp())  # 00:00 in Sweden

TEXT = ("📢 **PetUniverse Tracker is closing**\n"
        "petsuniverse.org no longer allows API access, so the bot can't read new stats and won't continue.\n"
        f"It will be closed <t:{CLOSE_AT}:f> (<t:{CLOSE_AT}:R>).\n"
        "You can see all the stats on the website now: https://petsuniverse.org/clans\n"
        "Thank you for using the bot! 🐝")


async def say(bot, gid, channel_id):
    try:
        ch = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)
        await ch.send(TEXT, allowed_mentions=discord.AllowedMentions.none())
    except Exception as ex:
        log.warning("closing notice to server %s failed: %s", gid, str(ex)[:150])
        return False
    db.log_post(gid, channel_id, "📢 closing", "shutdown notice")
    return True


def channels(table):
    rows = db.q(f"SELECT guild_id, channel_id FROM {table} WHERE channel_id IS NOT NULL")
    return list(dict.fromkeys((r["guild_id"], r["channel_id"]) for r in rows))


async def announce(bot):
    """One notice in each channel where the war cards went; a server without one gets it in another
    channel the bot posts to. Told channels are remembered, so a restart never posts it again."""
    done = set(db.get("closing_channels", []))
    told = set()  # servers that have the notice
    for table in ("war", "rubies", "hatch_clans", "hatch_players"):
        for gid, channel_id in channels(table):
            if table != "war" and gid in told:
                continue
            if channel_id not in done:
                if not await say(bot, gid, channel_id):
                    continue
                done.add(channel_id)
                db.put("closing_channels", sorted(done))
            told.add(gid)
    log.info("closing notice is in %d channels of %d servers", len(done), len(told))


async def run(bot):
    await bot.wait_until_ready()
    await announce(bot)


def setup(bot):
    async def answer(i: discord.Interaction):
        """Runs before every command: answer with the notice instead of running it."""
        if i.type is discord.InteractionType.autocomplete:
            await i.response.autocomplete([])
            return False
        await i.response.send_message(TEXT, ephemeral=True)
        db.log_cmd(i.guild_id or 0, i.channel_id or 0, i.user.id, str(i.user),
                   "/" + (i.command.qualified_name if i.command else "?"), "", True,
                   replies.take(i.token) or "📢 shutdown notice")
        return False

    bot.tree.interaction_check = answer
