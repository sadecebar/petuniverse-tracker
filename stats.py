"""/stats player: a player's stats from petsuniverse.org as a picture, with page buttons."""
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
_cache = {}  # uid -> (t, data), so flipping pages and repeat lookups don't hit the site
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


class StatsView(discord.ui.View):
    def __init__(self, owner_id, data, pg, avatar, clan):
        super().__init__(timeout=300)
        self.owner_id, self.data, self.pg, self.avatar, self.clan = owner_id, data, pg, avatar, clan
        self.i = 0
        self.png = {}
        self.msg = None
        if len(pg) < 2:
            self.clear_items()

    async def render_page(self):
        if self.i not in self.png:
            title, body = self.pg[self.i]
            html = statscard.build(self.data, self.i + 1, len(self.pg), title, body, self.avatar, self.clan)
            self.png[self.i] = await render.render(html, width=640, card_width=600)
        return self.png[self.i]

    async def flip(self, i: discord.Interaction, step):
        if i.user.id != self.owner_id:
            return await i.response.send_message("These pages belong to whoever ran the command. "
                                                 "Use `/stats player` to look one up yourself.", ephemeral=True)
        await i.response.defer()
        self.i = (self.i + step) % len(self.pg)
        png = await self.render_page()
        if not png:
            return await i.followup.send("Couldn't draw that page, try again in a minute.", ephemeral=True)
        await i.edit_original_response(attachments=[discord.File(io.BytesIO(png), "stats.png")], view=self)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def back(self, i: discord.Interaction, b):
        await self.flip(i, -1)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def fwd(self, i: discord.Interaction, b):
        await self.flip(i, 1)

    async def on_timeout(self):
        if self.msg:
            try:
                await self.msg.edit(view=None)
            except Exception:
                pass


def setup(bot):
    g = app_commands.Group(name="stats", description="Look up stats from petsuniverse.org")

    @g.command(name="player", description="A player's stats, like on the Pets Universe site")
    @app_commands.describe(roblox="The player's Roblox username (leave empty for your own, if you used /link)")
    @app_commands.checks.cooldown(1, 8.0, key=lambda i: i.user.id)
    async def player(i: discord.Interaction, roblox: str = None):
        await i.response.defer()
        name = (roblox or "").strip()
        if not name:
            row = db.q("SELECT username FROM links WHERE guild_id=? AND user_id=? LIMIT 1", i.guild_id or 0, i.user.id)
            if not row:
                return await i.followup.send("Tell me whose stats: `/stats player roblox:<username>`. "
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
        pg = statscard.pages(data)
        avatar = (await pu.headshots([p["uid"]])).get(int(p["uid"]))
        clan = data.get("clan") if isinstance(data.get("clan"), dict) else None
        if clan and clan.get("icon"):
            clan = {**clan, "icon_url": (await pu.asset_icons([clan["icon"]])).get(int(clan["icon"]))}
        view = StatsView(i.user.id, data, pg, avatar, clan)
        png = await view.render_page()
        if not png:
            return await i.followup.send("Couldn't draw the picture, try again in a minute.")
        view.msg = await i.followup.send(file=discord.File(io.BytesIO(png), "stats.png"), view=view, wait=True)

    bot.tree.add_command(g)
