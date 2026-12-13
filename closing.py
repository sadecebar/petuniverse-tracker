"""The bot is closing because petsuniverse.org no longer allows API access. Until CLOSE_AT it only
says so: once in every server, then every hour in the war channels, and as the answer to any command.
It asks the website for nothing."""
import asyncio
import logging
import time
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
    """Once per server (remembered across restarts), in the first channel the bot posts to that works."""
    done = set(db.get("closing_sent", []))
    for table in ("war", "rubies", "hatch_clans", "hatch_players"):
        for gid, channel_id in channels(table):
            if gid not in done and await say(bot, gid, channel_id):
                done.add(gid)
                db.put("closing_sent", sorted(done))
    log.info("closing notice sent to %d servers", len(done))


async def hourly(bot, hour):
    """The explanation where the hourly war cards used to come, once per hour."""
    if db.get("closing_hour") == hour:
        return
    db.put("closing_hour", hour)
    sent = [await say(bot, gid, channel_id) for gid, channel_id in channels("war")]
    log.info("hourly closing notice sent to %d of %d war channels", sum(sent), len(sent))


async def run(bot):
    await bot.wait_until_ready()
    await announce(bot)
    while not bot.is_closed():
        hour = (int(time.time()) // 3600 + 1) * 3600
        if hour >= CLOSE_AT:
            return
        await asyncio.sleep(hour + 15 - time.time())
        await hourly(bot, hour)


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
