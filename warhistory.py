"""War history: when a war ends, save how every player in the top 50 clans placed, and show a
player's past wars with /warhistory. The site only shows the current war, so this is the only record."""
import asyncio
import io
import logging
import time

import discord
from discord import app_commands

import db
import pu
import render
import war
import warhistcard

log = logging.getLogger("warhistory")
TOP_CLANS = 50      # the site's season ranking lists 50 clans
STAGES_S = (900, 4500)  # saves: 15 min after the war ends (before players switch clans), and again after the
                        # site's next hourly update (final points). A later save only adds or updates players.
CHECK_EVERY_S = 600
MAX_TRIES = 3       # a war is retried this often if the site only answered for part of the clans


async def archive(b):
    """Save the final standings of the top clans of war `b`. Returns True when it is done."""
    season = await pu.season_clans()
    cur = pu.BATTLE["b"]
    if not cur or cur.get("id") != b["id"]:
        log.warning("war %s: the site already shows another war, can't save it", b.get("id"))
        return False
    clans = sorted(season, key=lambda c: c.get("rank_season") or 999)[:TOP_CLANS]
    players, ok = [], 0
    for c in clans:
        d = await pu.clan_fresh(c["id"])
        ms = [m for m in d.get("members") or [] if m.get("p") is not None]
        if not ms:
            continue
        ok += 1
        ranked = sorted((m for m in ms if float(m["p"]) > 0), key=lambda m: -float(m["p"]))
        for n, m in enumerate(ranked, 1):
            players.append({"m": m, "c": c, "in_clan": n, "size": len(ms)})
    players.sort(key=lambda x: -float(x["m"]["p"]))
    rec = db.get(f"war_archive:{b['id']}") or {}
    tries = int(rec.get("tries") or 0) + 1
    complete = ok >= len(clans) * 0.8
    saved = bool(players and (complete or tries >= MAX_TRIES))
    if saved:
        con = db.con()
        con.execute("BEGIN")
        try:
            con.executemany(  # replace per player: someone saved earlier who has since left a clan stays
                "INSERT OR REPLACE INTO war_results VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(b["id"], b.get("name"), b["end"], int(x["m"]["u"]), x["m"].get("n"), x["m"].get("d"),
                  float(x["m"]["p"]), place, len(players), x["in_clan"], x["size"], x["c"]["id"], x["c"].get("name"),
                  x["c"].get("tag"), x["c"].get("rank_season"), float(x["c"].get("points") or 0))
                 for place, x in enumerate(players, 1)])
            con.execute("COMMIT")
        except Exception:
            con.execute("ROLLBACK")
            raise
        log.info("war %s: save %d done, %d players from %d/%d clans", b["id"], int(rec.get("n") or 0) + 1,
                 len(players), ok, len(clans))
    db.put(f"war_archive:{b['id']}", {"at": time.time(), "settled": bool(b.get("settled")),
                                      "tries": 0 if saved else tries, "n": int(rec.get("n") or 0) + (1 if saved else 0),
                                      "players": len(players)})
    return bool(players)


class Archiver:
    def __init__(self, bot):
        self.bot = bot

    async def check(self):
        b = war.remember_battle(await pu.battle(max_age=CHECK_EVERY_S))
        if war.phase(b) != "ended":
            return
        rec = db.get(f"war_archive:{b['id']}") or {}
        n = int(rec.get("n") or 0)
        due = n < len(STAGES_S) and time.time() >= b["end"] + STAGES_S[n]
        resettle = n >= len(STAGES_S) and b.get("settled") and not rec.get("settled")  # points may move at settling
        if due or resettle:
            await archive(b)

    async def run(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                await self.check()
            except Exception:
                log.exception("war archive failed")
            await asyncio.sleep(CHECK_EVERY_S)


def setup(bot):
    @bot.tree.command(name="warhistory", description="How a player placed in past clan wars")
    @app_commands.describe(roblox="The player's Roblox username (leave empty for your own, if you used /link)")
    @app_commands.checks.cooldown(1, 8.0, key=lambda i: i.user.id)
    async def warhistory(i: discord.Interaction, roblox: str = None):
        await i.response.defer()
        name = (roblox or "").strip()
        if not name:
            row = db.q("SELECT username FROM links WHERE guild_id=? AND user_id=? LIMIT 1", i.guild_id or 0, i.user.id)
            if not row:
                return await i.followup.send("Tell me whose wars: `/warhistory roblox:<username>`. "
                                             "(Or link your own account with `/link` and leave it empty.)")
            name = row[0]["username"]
        try:
            hit, sugg = await pu.find_player(name)
            if not hit:
                tip = ", ".join(f"**{s.get('display')}** (@{s.get('name')})" for s in sugg)
                return await i.followup.send(
                    f"I can't find **{name}** on petsuniverse.org." + (f" Did you mean: {tip}?" if tip else
                    " Use the Roblox username."))
            avatar = (await pu.headshots([hit["uid"]])).get(int(hit["uid"]))
        except pu.SiteError as e:  # the website is closed to the bot: look the player up in the saved results
            old = db.q("SELECT uid, name, display FROM war_results WHERE lower(name)=lower(?) OR lower(display)=lower(?) "
                       "ORDER BY lower(name)=lower(?) DESC, war_end DESC LIMIT 1", name, name, name)
            if not old:
                return await i.followup.send(f"No saved war results for **{name}**. Use the Roblox username.\n{e}")
            hit = old[0]
            avatar = (await pu.headshots([hit["uid"]])).get(int(hit["uid"]))
        rows = db.q("SELECT * FROM war_results WHERE uid=? ORDER BY war_end DESC LIMIT 8", int(hit["uid"]))
        saved = db.q("SELECT war_name, war_end FROM war_results GROUP BY war_id ORDER BY war_end")
        who = hit.get("display") or hit.get("name")
        if not rows:
            have = ", ".join(r["war_name"] for r in saved) or "none yet"
            return await i.followup.send(
                f"No saved war results for **{who}**. The bot saves how the top {TOP_CLANS} clans placed when each war "
                f"ends (saved so far: {have}). Players outside those clans, with 0 points, or who changed clan before the "
                f"save aren't in it.")
        png = await render.render(warhistcard.build(hit, rows, avatar), width=800, card_width=760)
        if not png:
            return await i.followup.send("Couldn't draw the picture, try again in a minute.")
        await i.followup.send(file=discord.File(io.BytesIO(png), "warhistory.png"))
        db.log_post(i.guild_id or 0, i.channel_id or 0, "🏅 war history", f"{who} (@{hit.get('name')})", png)

    return Archiver(bot)
