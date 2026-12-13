"""/clanhour: what each member of a top 10 clan earned in the last saved hour. Nothing is posted by itself.

The site updates every clan's points once an hour. For the 10 best clans of the season the bot keeps only the two
newest readings, so the older one is dropped as soon as a new one is saved."""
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

log = logging.getLogger("tophour")
TOP = 10
CHECK_EVERY_S = 300
MIN_GAP_S = 1800  # two readings closer than this aren't an hour: keep the older one
MAX_GAP_S = 5400  # further apart (the bot was off): that isn't "last hour" either, start over


def key(cid):
    return f"tophour:{cid}"


def reading(c, rank):
    return {"t": float(c.get("at") or time.time()), "at": c.get("at"), "rank": rank, "points": float(c.get("points") or 0),
            "m": {str(m["u"]): float(m["p"]) for m in c.get("members") or [] if m.get("p") is not None}}


def save(cid, c, rank):
    """Put the clan's newest reading in place; the one before it becomes "an hour ago"."""
    new = reading(c, rank)
    if not new["m"]:
        return
    rec = db.get(key(cid))
    prev = None
    if rec:
        gap = new["t"] - rec["cur"]["t"]
        if gap < MIN_GAP_S:
            return
        if gap <= MAX_GAP_S:
            prev = rec["cur"]
    db.put(key(cid), {"clan": {"name": c.get("name"), "tag": c.get("tag"), "icon": c.get("icon"),
                               "points": float(c.get("points") or 0),
                               "members": [{k: m.get(k) for k in ("u", "n", "d", "p")} for m in c["members"]]},
                      "prev": prev, "cur": new})


async def update():
    """Read the top clans whose saved reading is older than what the site has now."""
    season = await pu.season_clans()
    top = sorted(season, key=lambda c: -float(c.get("points") or 0))[:TOP]
    if not top:
        return
    db.put("tophour_list", [{"id": c["id"], "name": c.get("name"), "tag": c.get("tag")} for c in top])
    first = await pu.clan_fresh(top[0]["id"])  # all clans are updated together: one tells if there is news
    newest = float(first.get("at") or 0)
    saved = 0
    for rank, c in enumerate(top, 1):
        rec = db.get(key(c["id"]))
        if rec and newest and newest - rec["cur"]["t"] < MIN_GAP_S:
            continue
        d = first if rank == 1 else await pu.clan_fresh(c["id"])
        save(c["id"], d, rank)
        saved += 1
    for r in db.q("SELECT k FROM kv WHERE k LIKE 'tophour:%'"):  # clans long gone from the top 10
        rec = db.get(r["k"])
        if not rec or time.time() - rec["cur"]["t"] > 3 * 3600:
            db.x("DELETE FROM kv WHERE k=?", r["k"])
    if saved:
        log.info("top clans: new reading for %d of %d", saved, len(top))


def find(text):
    """A top 10 clan by id, name or tag."""
    t = (text or "").strip().lower().strip("[]")
    return next((c for c in db.get("tophour_list", []) if t in (c["id"].lower(), (c["name"] or "").lower(),
                                                                (c["tag"] or "").lower())), None)


async def build(gid, rec, tag="⏱️ LAST HOUR"):
    """(picture, one line with the best earners) for a clan that has two readings."""
    c, cur, tz = rec["clan"], rec["cur"], db.tz(gid)
    rows, prev = war.rows_for(c, [rec["prev"]], cur["t"], tz)
    for r in rows:
        r["today"] = None  # only the last hour is kept, so there is no "today" figure
    heads = await pu.headshots([int(r["u"]) for r in rows])
    icon = (await pu.asset_icons([c.get("icon")])).get(int(c["icon"])) if c.get("icon") else None
    png = await render.render(war.card_html(c, rows, prev, cur, tz, icon, heads, tag), width=1240, card_width=1200)
    top = [r for r in rows if r["hour"]][:3]
    return png, ", ".join(f"{r['name']} +{war.sh(r['hour'])}" for r in top)


class TopHour:
    def __init__(self, bot):
        self.bot = bot

    async def run(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            try:
                await update()
            except pu.SiteError as e:
                log.warning("top clans: %s", e)
            except Exception:
                log.exception("top clans reading failed")
            await asyncio.sleep(CHECK_EVERY_S)


def setup(bot):
    @bot.tree.command(name="clanhour", description="What a top 10 clan's members earned in the last hour")
    @app_commands.describe(clan="One of the 10 best clans of the season (name or tag)")
    @app_commands.checks.cooldown(1, 8.0, key=lambda i: i.user.id)
    async def clanhour(i: discord.Interaction, clan: str):
        hit = find(clan)
        if not hit:
            names = ", ".join(f"**{c['name']}** [{c['tag']}]" for c in db.get("tophour_list", []))
            return await i.response.send_message(
                f"I only keep the hour for the top {TOP} clans, and **{clan}** isn't one of them.\n" +
                (f"Right now those are: {names}." if names else "I haven't read the ranking yet, try in a minute."),
                ephemeral=True)
        rec = db.get(key(hit["id"]))
        await i.response.defer()
        if not rec or not rec.get("prev"):  # no full hour of its own: the war tracker's last saved one
            c, cur = await war.current(hit["id"])
            older = [x for x in war.snaps(hit["id"]) if cur and x["t"] < cur["t"] - 1]
            prev = war.prev_snap(older, cur["t"]) if older else None
            if not prev or cur["t"] - prev["t"] > MAX_GAP_S:
                return await i.followup.send(f"petsuniverse.org closed its API before the bot had saved a full hour "
                                             f"for **{hit['name']}**. See https://petsuniverse.org/clans")
            rec = {"clan": c, "cur": cur, "prev": prev}
        png, summary = await build(i.guild_id or 0, rec)
        text = f"⏱️ **{rec['clan']['name']}**, from <t:{int(rec['prev']['t'])}:f> to <t:{int(rec['cur']['t'])}:t>"
        text += "\n⚠️ petsuniverse.org closed its API, so this is the last hour the bot could read."
        if war.phase(db.get("war_battle")) in ("before", "ended"):
            text += f"\n⏸️ {war.phase_text()}. War points only move during a war."
        if not png:
            return await i.followup.send(f"{text}\nI couldn't draw the picture. Best this hour: {summary or 'nobody'}.")
        await i.followup.send(text, file=discord.File(io.BytesIO(png), "clanhour.png"))
        db.log_post(i.guild_id or 0, i.channel_id or 0, "⏱️ clan hour", rec["clan"]["name"], png)

    @clanhour.autocomplete("clan")
    async def _ac(i: discord.Interaction, cur: str):
        t = cur.lower()
        return [app_commands.Choice(name=f"{c['name']} [{c['tag']}]"[:100], value=c["id"])
                for c in db.get("tophour_list", [])
                if t in (c["name"] or "").lower() or t in (c["tag"] or "").lower()][:25]

    return TopHour(bot)
