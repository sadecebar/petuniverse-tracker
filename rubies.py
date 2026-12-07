"""💎 Rubies: how many rubies each tracked player (a clan's members and/or single players) has,
makes per hour and today. Every player is read once an hour; each server gets a picture every
few hours (4 by default).
"""
import asyncio
import html
import io
import logging
import time
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands

import db
import pu
import render
import rubycard
import rubyplayer

log = logging.getLogger("rubies")
WINDOW_H = 4
KEEP_S = 9 * 86400
SUF = ["", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc"]
STATUS = {"last_round": 0.0}


def short(v, signed=False):
    if v is None:
        return "?"
    sign = ("+" if v >= 0 else "-") if signed else ("-" if v < 0 else "")
    a, ex = abs(v), 0
    while a >= 1000 and ex < len(SUF) - 1:
        a, ex = a / 1000, ex + 1
    t = f"{a:.2f}" if a < 10 else f"{a:.1f}" if a < 100 else f"{a:.0f}"
    if "." in t and (ex or float(t).is_integer()):
        t = t.rstrip("0").rstrip(".")
    return f"{sign}{t}{SUF[ex]}"


def dur(h):
    m = int(round(h * 60))
    if m < 60:
        return f"{m}m"
    return f"{m // 60}h" if m % 60 == 0 else f"{m // 60}h {m % 60:02d}m"


# ------------------------------------------------------------------ who to track
async def people(gid):
    """[(uid, name)] of everyone this server tracks: its clan's members + its single players."""
    out = {}
    for t in db.q("SELECT * FROM rubies_targets WHERE guild_id=?", gid):
        if t["kind"] == "player":
            out.setdefault(int(t["ref"]), t["name"])
        else:
            ms, _ = await pu.clan_members(t["ref"])
            for m in ms:
                if m.get("u"):
                    out.setdefault(int(m["u"]), m.get("n") or m.get("d") or str(m["u"]))
    return list(out.items())


async def groups(gid):
    """One picture per tracked clan, plus one for the single players that aren't in those clans.
    [(title, [(uid, name)], clan target or None)]"""
    out, seen = [], set()
    ts = db.q("SELECT * FROM rubies_targets WHERE guild_id=? ORDER BY name", gid)
    for t in ts:
        if t["kind"] != "clan":
            continue
        ms, _ = await pu.clan_members(t["ref"])
        ppl = [(int(m["u"]), m.get("n") or m.get("d") or str(m["u"])) for m in ms if m.get("u")]
        seen.update(u for u, _ in ppl)
        out.append((t["name"], ppl, t))
    solo = [(int(t["ref"]), t["name"]) for t in ts if t["kind"] == "player" and int(t["ref"]) not in seen]
    if solo:
        out.append(("Players", solo, None))
    return out


def hist(uid):
    return db.get(f"rub:{uid}", [])


async def read_player(uid, name):
    """One snapshot [time, rubies, place, name] from the player's profile, or None."""
    try:
        p = (await pu.api(f"r=player&id={uid}", "/players")).get("player") or {}
    except pu.SiteError as ex:
        log.warning("player %s failed: %s", uid, ex)
        return None
    v = (p.get("stats") or {}).get("TotalRubies")
    if v is None:
        return None
    return [int(p.get("at") or time.time()), float(v), (p.get("ranks") or {}).get("RubiesInfo"), p.get("name") or name]


def day_start(lst, at, tz):
    """(snapshot, label) to measure "today" from: the one at midnight, else the first one today.
    lst = [[time, ...], ...] oldest first."""
    midnight = datetime.fromtimestamp(at, tz).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    base = [x for x in lst if x[0] <= midnight + 15 * 60]
    if base and midnight - base[-1][0] <= 75 * 60:
        return base[-1], "since 00:00"
    todays = [x for x in lst[:-1] if x[0] >= midnight]
    if todays:
        return todays[0], f"since {datetime.fromtimestamp(todays[0][0], tz):%H:%M} (tracking started)"
    return None, ""


async def fetch_board():
    """(time, [[uid, name, rubies], ...]) of the site's Rubies leaderboard (top 50)."""
    d = await pu.api("r=boards", "/players")
    b = next((x for x in d.get("boards") or [] if x.get("id") == "Rubies"), None)
    if not b or not b.get("rows"):
        raise pu.SiteError("no rubies board in the site's answer")
    return int(b.get("at") or time.time()), [[r.get("u"), r.get("n"), float(r.get("v") or 0)] for r in b["rows"]]


async def snapshot_board():
    """Keep the leaderboard for a few hours, so a single player's picture can show how fast the
    players around them are going."""
    try:
        at, rows = await fetch_board()
    except pu.SiteError as ex:
        log.warning("rubies board failed: %s", ex)
        return
    lst = [x for x in db.get("rub_board", []) if time.time() - x[0] < 7 * 3600 and x[0] != at]
    lst.append([at, rows])
    db.put("rub_board", lst)


async def snapshot_donations(cid):
    """Each member's all-time donated rubies (from the clan page), one snapshot per hour."""
    c = await pu.clan_fresh(cid)
    ms = c.get("members") or []
    if not ms:
        return
    now = time.time()
    lst = [x for x in db.get(f"don:{cid}", []) if now - x[0] < KEEP_S and now - x[0] > 120]
    lst.append([now, {str(m["u"]): float(m.get("c") or 0) for m in ms if m.get("u")}])
    db.put(f"don:{cid}", lst)


async def snapshot_all():
    """Read every tracked player once (shared by all servers), and every tracked clan's donations."""
    everyone = {}
    for r in db.q("SELECT DISTINCT guild_id FROM rubies_targets"):
        for uid, name in await people(r["guild_id"]):
            everyone.setdefault(uid, name)
    for r in db.q("SELECT DISTINCT ref FROM rubies_targets WHERE kind='clan'"):
        await snapshot_donations(r["ref"])
    if db.q("SELECT 1 FROM rubies_targets WHERE kind='player' LIMIT 1"):
        await snapshot_board()
    now = time.time()
    ok = 0
    for uid, name in everyone.items():
        h = hist(uid)
        if h and now - h[-1][0] < 40 * 60:  # read recently (e.g. just added): skip this hour
            continue
        s = await read_player(uid, name)
        if s:
            h = [x for x in h if now - x[0] < KEEP_S] + [s]
            db.put(f"rub:{uid}", h)
            ok += 1
    log.info("rubies: %d/%d players read", ok, len(everyone))


# ------------------------------------------------------------------ the report
def row_for(uid, name, tz):
    """Per hour (last ~4 h) and made today, from the player's hourly snapshots."""
    h = hist(uid)
    if not h:
        return None
    at, v, _place, nm = h[-1]
    r = {"uid": uid, "name": nm or name, "rate": None, "today": None, "hours": None, "label": "", "donated": None}
    older = h[:-1]
    target = at - WINDOW_H * 3600
    best = min(older, key=lambda x: abs(x[0] - target), default=None)
    old = best if best and abs(best[0] - target) <= 75 * 60 else None
    if old is None and older and at - older[0][0] >= 3600:
        old = older[0]
    if old and at > old[0] + 600:
        r["rate"] = (v - old[1]) / ((at - old[0]) / 3600)
        r["hours"] = (at - old[0]) / 3600
    start, r["label"] = day_start(h, at, tz)
    if start and at > start[0] + 600:
        r["today"] = v - start[1]
    return r


def donated_today(cid, tz):
    """({uid: donated today}, label, clan total) from the clan's donation snapshots."""
    lst = db.get(f"don:{cid}", [])
    if len(lst) < 2:
        return {}, "", None
    cur = lst[-1]
    start, label = day_start(lst, cur[0], tz)
    if not start or start is cur:
        return {}, "", None
    out = {u: max(0.0, c - start[1][u]) for u, c in cur[1].items() if u in start[1]}
    return out, label, sum(out.values())


async def report_html(gid, title, ppl, clan, tag="💎 RUBIES"):
    tz = db.tz(gid)
    rows = [r for r in (row_for(u, n, tz) for u, n in ppl) if r]
    if not rows:
        return None, 0
    clans = [clan] if clan else []
    e = lambda x: html.escape(str(x))
    tiles = []
    for c in clans[:4]:
        don, label, total = donated_today(c["ref"], tz)
        for r in rows:
            if str(r["uid"]) in don:
                r["donated"] = don[str(r["uid"])]
        val = e(short(total)) if total is not None else "…"
        tiles.append(f'<div class="tile main"><div class="k">{e(c["name"])} · donated to the clan today</div>'
                     f'<div class="v">{val}</div>'
                     f'<div class="s">{e(label or "shows from the next hourly check")}</div></div>')
    rows.sort(key=lambda r: (r["today"] is None, -(r["today"] or 0), -(r["rate"] or 0)))
    heads = await pu.headshots([r["uid"] for r in rows])

    def cell(v, cls="g"):
        return f'<div class="c {cls}">{e(v)}</div>' if v is not None else '<div class="c dim">…</div>'
    lines = []
    for i, x in enumerate(rows):
        img = f'<img class="pic" src="{e(heads[x["uid"]])}">' if heads.get(x["uid"]) else '<div class="pic"></div>'
        if x["donated"] is not None:
            don = short(x["donated"])
        else:
            don = None if clans else "–"
        top = " top" if i == 0 else ""
        lines.append(f'<div class="ar{top}">{img}<div class="n">{e(x["name"])}</div>'
                     + cell(short(x["rate"]) + "/h" if x["rate"] is not None else None)
                     + cell(short(x["today"], True) if x["today"] is not None else None, "")
                     + cell(don, "d")
                     + '</div>')
    loc = datetime.now(tz)
    stamp = f"{loc:%a %d %b · %H:%M}" + (" UTC" if str(tz) == "UTC" else "")
    hd = '<div class="hd"><div></div><div>Player</div><div>Per hour</div><div>Today</div><div>Donated</div></div>'
    if two_col(len(rows)):  # many players: two columns, like the war card, so the picture stays readable
        n = (len(lines) + 1) // 2
        second = hd if len(lines) > 1 else "<div></div>"
        table = (f'<div class="hd2">{hd}{second}</div>'
                 f'<div class="cols2" style="grid-template-rows:repeat({n},auto)">{"".join(lines)}</div>')
        cls, css = "card wide w2", rubycard.CSS + rubycard.ACC_CSS + RUB_CSS + TWO_COL_CSS
    else:
        table = hd + "".join(lines)
        cls, css = "card wide", rubycard.CSS + rubycard.ACC_CSS + RUB_CSS
    label = next((r["label"] for r in rows if r["label"]), "")
    foot = "Per hour = last 4 h · Today = " + (label or "from the first check today") + " · checked every hour"
    what = title.upper()
    top_tiles = f'<div class="sum don">{"".join(tiles)}</div>' if tiles else '<div style="height:16px"></div>'
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><div class="{cls}">
<div class="top"><div class="tag">{e(tag)} · {e(what)}</div><div class="when">{e(stamp)}</div></div>
{top_tiles}
{table}
<div class="foot"><span>{e(foot)}</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""
    return page, len(rows)


def two_col(n):
    return n > 8


RUB_CSS = """
.sum.don{grid-template-columns:repeat(auto-fit,minmax(0,1fr))}
.sum.don .tile .v{font-size:34px}
.hd,.ar{grid-template-columns:44px minmax(0,1fr) 120px 120px 130px}
.ar .c{font-size:18px}
.ar .c.d{color:#fcd34d}
"""

TWO_COL_CSS = """
.card.wide.w2{width:1200px}
.hd2{display:grid;grid-template-columns:1fr 1fr;column-gap:16px;position:relative}
.cols2{display:grid;grid-template-columns:1fr 1fr;grid-auto-flow:column;column-gap:16px;position:relative}
.w2 .hd,.w2 .ar{grid-template-columns:42px minmax(0,1fr) 96px 96px 110px;gap:10px}
.w2 .ar .n{font-size:17px}
.w2 .ar .c{font-size:17px}
"""


async def report_pngs(gid, tag="💎 RUBIES"):
    """[(title, png or None, number of players)], one per clan (+ one for single players);
    groups without data yet are left out."""
    out = []
    for title, ppl, clan in await groups(gid):
        if clan is None and len(ppl) == 1:  # one single player: a full card instead of a one-row table
            try:
                page = await rubyplayer.build(gid, ppl[0][0], ppl[0][1], tag)
            except Exception:
                log.exception("player card failed")
                page = None
            if page:
                out.append((ppl[0][1], await render.render(page, width=900, card_width=820), 1))
                continue
        page, n = await report_html(gid, title, ppl, clan, tag)
        if not page:
            continue
        wide = two_col(n)
        png = await render.render(page, width=1240 if wide else 900, card_width=1200 if wide else 820)
        out.append((title, png, n))
    return out


async def post_report(bot, gid, channel_id, tag="💎 RUBIES"):
    """Posts one picture per clan; returns [(title, png or None)], or False with no data at all."""
    pics = await report_pngs(gid, tag)
    if not pics:
        return False
    ch = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)
    for title, png, n in pics:
        if png:  # a plain picture (no embed box): Discord shows it bigger
            await ch.send(file=discord.File(io.BytesIO(png), "rubies.png"))
        else:
            await ch.send(f"💎 Rubies report for **{title}** ({n} players) couldn't be drawn this time.")
    return [(title, png) for title, png, _ in pics]


# ------------------------------------------------------------------ the loop
class RubiesTracker:
    def __init__(self, bot):
        self.bot = bot

    async def round(self):
        if not db.q("SELECT 1 FROM rubies_targets LIMIT 1"):
            return
        await snapshot_all()
        now = time.time()
        for s in db.q("SELECT * FROM rubies WHERE channel_id IS NOT NULL"):
            every = max(1, int(s["every_h"] or 4))
            hour = datetime.now(db.tz(s["guild_id"])).hour
            due = hour % every == 0 or now - (s["last_post"] or 0) > every * 3600 + 900
            if not due or now - (s["last_post"] or 0) < every * 3600 - 900:
                continue
            try:
                pics = await post_report(self.bot, s["guild_id"], s["channel_id"])
                if pics is not False:
                    db.x("UPDATE rubies SET last_post=? WHERE guild_id=?", now, s["guild_id"])
                    for title, png in pics:
                        db.log_post(s["guild_id"], s["channel_id"], "💎 rubies", title, png)
            except Exception as ex:
                log.warning("rubies post to %s failed: %s", s["guild_id"], str(ex)[:150])
                db.put(f"err:{s['guild_id']}", f"rubies post failed: {str(ex)[:150]}")
        STATUS["last_round"] = time.time()

    async def run(self):
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            now = datetime.now(timezone.utc)
            nxt = (now + timedelta(hours=1)).replace(minute=2, second=0, microsecond=0)
            if now.minute < 2:
                nxt = now.replace(minute=2, second=0, microsecond=0)
            await asyncio.sleep((nxt - now).total_seconds())
            try:
                await self.round()
            except Exception:
                log.exception("rubies round failed")


def status_line(gid):
    s = db.q("SELECT * FROM rubies WHERE guild_id=?", gid)
    ts = db.q("SELECT * FROM rubies_targets WHERE guild_id=?", gid)
    if not s or not ts:
        return "💎 Rubies: off · `/rubies add-clan` or `/rubies add-player`"
    names = ", ".join(("🛡️ " if t["kind"] == "clan" else "") + t["name"] for t in ts[:8])
    lp = s[0]["last_post"]
    return (f"💎 Rubies: {names} → <#{s[0]['channel_id']}> · every {s[0]['every_h']}h" +
            (f" · last <t:{int(lp)}:R>" if lp else ""))


# ------------------------------------------------------------------ commands
def setup(bot):
    from hatches import can_post
    tracker = RubiesTracker(bot)
    g = app_commands.Group(name="rubies", description="Rubies per hour and per day for a clan or players",
                           default_permissions=discord.Permissions(manage_guild=True), guild_only=True)

    def set_channel(gid, channel_id):
        db.x("INSERT INTO rubies(guild_id, channel_id) VALUES(?,?) ON CONFLICT(guild_id) DO UPDATE SET channel_id=excluded.channel_id",
             gid, channel_id)

    async def first_read(gid):
        """Read the new players right away, so the first picture can already show rates sooner."""
        for t in db.q("SELECT ref FROM rubies_targets WHERE guild_id=? AND kind='clan'", gid):
            if not db.get(f"don:{t['ref']}"):
                await snapshot_donations(t["ref"])
        for uid, name in await people(gid):
            if not hist(uid):
                s = await read_player(uid, name)
                if s:
                    db.put(f"rub:{uid}", [s])

    @g.command(name="add-clan", description="Track the rubies of every member of this clan")
    @app_commands.describe(clan="The clan's name or tag, as on petsuniverse.org/clans", channel="Where the picture is posted")
    async def add_clan(i: discord.Interaction, clan: str, channel: discord.TextChannel):
        await i.response.defer(ephemeral=True)
        if miss := can_post(channel, i.guild.me):
            return await i.followup.send(f"I can't post in {channel.mention}, I'm missing: **{', '.join(miss)}**.")
        try:
            c, sugg = await pu.find_clan(clan)
        except pu.SiteError as ex:
            return await i.followup.send(f"petsuniverse.org didn't answer ({ex}). Try again in a minute.")
        if not c:
            tip = ", ".join(f"**{s['name']}** [{s['tag']}]" for s in sugg)
            return await i.followup.send(f"No clan called **{clan}**." + (f" Did you mean: {tip}?" if tip else ""))
        db.x("INSERT OR REPLACE INTO rubies_targets VALUES (?,?,?,?)", i.guild_id, "clan", c["id"], c["name"])
        set_channel(i.guild_id, channel.id)
        ms, _ = await pu.clan_members(c["id"], max_age=0)
        await i.followup.send(f"✅ Tracking the rubies of **{c['name']}** ({len(ms)} members) → {channel.mention}. "
                              f"Reading them now; the picture comes every {db.q('SELECT every_h FROM rubies WHERE guild_id=?', i.guild_id)[0]['every_h']} hours "
                              f"(`/rubies every` to change).")
        await first_read(i.guild_id)

    @g.command(name="add-player", description="Track one player's rubies")
    @app_commands.describe(roblox="The player's Roblox username", channel="Where the picture is posted")
    async def add_player(i: discord.Interaction, roblox: str, channel: discord.TextChannel):
        await i.response.defer(ephemeral=True)
        if miss := can_post(channel, i.guild.me):
            return await i.followup.send(f"I can't post in {channel.mention}, I'm missing: **{', '.join(miss)}**.")
        try:
            u = await pu.roblox_user(roblox)
        except pu.SiteError as ex:
            return await i.followup.send(str(ex))
        if not u:
            return await i.followup.send(f"No Roblox user called **{roblox}**. Use the username, not the display name.")
        db.x("INSERT OR REPLACE INTO rubies_targets VALUES (?,?,?,?)", i.guild_id, "player", str(u["id"]), u["name"])
        set_channel(i.guild_id, channel.id)
        await i.followup.send(f"✅ Tracking the rubies of **@{u['name']}** → {channel.mention}.")
        await first_read(i.guild_id)

    @g.command(name="remove", description="Remove one clan or player from the rubies tracker")
    async def remove(i: discord.Interaction, name: str):
        n = db.x("DELETE FROM rubies_targets WHERE guild_id=? AND (ref=? OR lower(name)=lower(?))", i.guild_id, name, name)
        await i.response.send_message("✅ Removed." if n else f"**{name}** isn't tracked here.", ephemeral=True)

    @remove.autocomplete("name")
    async def _ac(i: discord.Interaction, cur: str):
        rows = db.q("SELECT kind, ref, name FROM rubies_targets WHERE guild_id=?", i.guild_id)
        return [app_commands.Choice(name=("🛡️ " if r["kind"] == "clan" else "👤 ") + r["name"], value=r["ref"])
                for r in rows if cur.lower() in r["name"].lower()][:25]

    @g.command(name="stop", description="Turn the rubies tracker off (removes every clan and player)")
    async def stop(i: discord.Interaction):
        n = db.x("DELETE FROM rubies_targets WHERE guild_id=?", i.guild_id)
        db.x("DELETE FROM rubies WHERE guild_id=?", i.guild_id)
        await i.response.send_message(f"✅ Rubies tracker off ({n} removed)." if n
                                      else "The rubies tracker isn't on here.", ephemeral=True)

    @g.command(name="every", description="How often the rubies picture is posted")
    @app_commands.describe(hours="Every 1, 2, 3, 4, 6, 8, 12 or 24 hours")
    @app_commands.choices(hours=[app_commands.Choice(name=f"every {h} hour{'s' if h > 1 else ''}", value=h)
                                 for h in (1, 2, 3, 4, 6, 8, 12, 24)])
    async def every(i: discord.Interaction, hours: app_commands.Choice[int]):
        if not db.q("SELECT 1 FROM rubies WHERE guild_id=?", i.guild_id):
            return await i.response.send_message("Add a clan or player first.", ephemeral=True)
        db.x("UPDATE rubies SET every_h=? WHERE guild_id=?", hours.value, i.guild_id)
        await i.response.send_message(f"✅ The rubies picture now comes {hours.name}.", ephemeral=True)

    @g.command(name="test", description="Show the rubies picture now, right here")
    async def test(i: discord.Interaction):
        s = db.q("SELECT * FROM rubies WHERE guild_id=?", i.guild_id)
        if not s or not db.q("SELECT 1 FROM rubies_targets WHERE guild_id=?", i.guild_id):
            return await i.response.send_message("Add a clan or player first.", ephemeral=True)
        await i.response.defer()  # the answer (the picture) goes in this channel
        await first_read(i.guild_id)
        pics = await report_pngs(i.guild_id, tag="🧪 TEST")
        note = f"🧪 Test post · the real ones go to <#{s[0]['channel_id']}>"
        if not pics:
            return await i.followup.send(note + "\nNo player data yet, try again in a minute.")
        for n_, (title, png, n) in enumerate(pics):
            txt = note if n_ == 0 else None
            if png:
                await i.followup.send(txt, file=discord.File(io.BytesIO(png), "rubies.png"))
                db.log_post(i.guild_id, i.channel_id, "🧪 rubies test", f"{title} · {n} players", png)
            else:
                await i.followup.send(f"{txt or ''}\n**{title}**: the picture couldn't be drawn this time.")

    bot.tree.add_command(g)
    return tracker
