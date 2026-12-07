"""/stats: a player's stats from petsuniverse.org as one picture."""
import io
import logging
import time

import discord
from discord import app_commands

import db
import pu
import render
import statscard

log = logging.getLogger("stats")
_cache = {}  # uid -> (t, data), so repeat lookups don't hit the site
CACHE_S = 90


async def player_data(uid):
    c = _cache.get(uid)
    if c and time.time() - c[0] < CACHE_S:
        return c[1]
    d = await pu.player(uid)
    if d:
        _cache[uid] = (time.time(), d)
        for k in [k for k, v in _cache.items() if time.time() - v[0] > 600]:
            _cache.pop(k, None)
    return d


def setup(bot):
    @bot.tree.command(name="stats", description="A player's stats, like on the Pets Universe site")
    @app_commands.describe(roblox="The player's Roblox username (leave empty for your own, if you used /link)")
    @app_commands.checks.cooldown(1, 8.0, key=lambda i: i.user.id)
    async def stats_(i: discord.Interaction, roblox: str = None):
        await i.response.defer()
        name = (roblox or "").strip()
        if not name:
            row = db.q("SELECT username FROM links WHERE guild_id=? AND user_id=? LIMIT 1", i.guild_id or 0, i.user.id)
            if not row:
                return await i.followup.send("Tell me whose stats: `/stats roblox:<username>`. "
                                             "(Or link your own account with `/link` and leave it empty.)")
            name = row[0]["username"]
        try:
            hit, sugg = await pu.find_player(name)
            if not hit:
                tip = ", ".join(f"**{s.get('display')}** (@{s.get('name')})" for s in sugg)
                return await i.followup.send(
                    f"I can't find **{name}** on petsuniverse.org." + (f" Did you mean: {tip}?" if tip else
                    " Players show up there after they join the game once. Use the Roblox username."))
            data = await player_data(hit["uid"])
        except pu.SiteError as e:
            return await i.followup.send(f"petsuniverse.org didn't answer ({e}). Try again in a minute.")
        if not data:
            return await i.followup.send(f"petsuniverse.org has no stats for **{name}** yet.")
        p = data["player"]
        if p.get("private"):
            return await i.followup.send(f"**{p.get('display') or p.get('name')}** turned on *Private Player Stats* "
                                         f"in the game, so their stats are hidden.")
        avatar = (await pu.headshots([p["uid"]])).get(int(p["uid"]))
        clan = data.get("clan") if isinstance(data.get("clan"), dict) else None
        if clan and clan.get("icon"):
            clan = {**clan, "icon_url": (await pu.asset_icons([clan["icon"]])).get(int(clan["icon"]))}
        png = await render.render(statscard.build(data, avatar, clan), width=1240, card_width=1200)
        if not png:
            return await i.followup.send("Couldn't draw the picture, try again in a minute.")
        await i.followup.send(file=discord.File(io.BytesIO(png), "stats.png"))
        db.log_post(i.guild_id or 0, i.channel_id or 0, "📊 stats", f"{p.get('display') or p.get('name')} (@{p.get('name')})", png)
