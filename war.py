"""⚔️ Clan war: every hour, a card with what each member of the server's clan earned in war points
that hour (and today), the clan's total gain and its placement in the season ranking.

One snapshot per clan per hour, shared by every server that follows that clan.
"""
import asyncio
import io
import logging
import time
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands

import clancard as cc
import db
import pu
import render
import warboard

log = logging.getLogger("war")
KEEP = 60  # snapshots per clan (2.5 days of hours)
STATUS = {"last_round": 0.0}
e, sh = cc.e, cc.sh
FINAL_WITHIN_S = 6 * 3600  # the final card is only posted this soon after the war's end


# ------------------------------------------------------------------ the war's schedule
def remember_battle(b):
    """Store the site's war (so a site hiccup doesn't lose it); returns the war to go by."""
    if isinstance(b, dict) and b.get("id") and b.get("start") and b.get("end"):
        db.put("war_battle", b)
        return b
    return db.get("war_battle")


def phase(b, now=None):
    """'on' during a war, 'ended' after it, 'before' when it hasn't started; None when unknown."""
    if not b or not b.get("start") or not b.get("end"):
        return None
    now = now or time.time()
    if now < b["start"]:
        return "before"
    return "on" if now < b["end"] else "ended"


def next_start(b):
    """When the next war starts, if the site says so."""
    if not b:
        return None
    if phase(b) == "before":
        return b["start"]
    n = b.get("next")
    if isinstance(n, dict) and n.get("start"):
        return n["start"]
    if isinstance(n, (int, float)) and n > time.time():
        return n
    return None


def phase_text(for_discord=True):
    """'Clan War #3 is on · ends in 2 days' / 'Clan War #3 ended … · next war starts …'."""
    b = db.get("war_battle")
    ph = phase(b)

    def at(ts, style="F"):
        return f"<t:{int(ts)}:{style}>" if for_discord else datetime.fromtimestamp(ts).strftime("%a %d %b %H:%M")

    name = (b or {}).get("name") or "The war"
    if ph == "on":
        return f"{name} is on · ends {at(b['end'], 'R') if for_discord else at(b['end'])}"
    nxt = next_start(b)
    soon = f"next war starts {at(nxt)}" if nxt else "next war not announced yet"
    if ph == "ended":
        return f"{name} ended {at(b['end'])} · {soon}"
    if ph == "before":
        return f"No war right now · {name} starts {at(b['start'])}"
    return ""


def war_start():
    """Start of the current (or just ended) war: older snapshots aren't compared with."""
    b = db.get("war_battle")
    return b["start"] if phase(b) in ("on", "ended") else None


# ------------------------------------------------------------------ data
def snaps(cid):
    return db.get(f"war:{cid}", [])


async def snapshot(cid, season=None):
    """Read the clan now and store a snapshot. Returns (snapshot, clan dict) or (None, clan)."""
    c = await pu.clan_fresh(cid)
    ms = [m for m in (c.get("members") or []) if m.get("p") is not None]
    if not ms:
        return None, c
    rank = c.get("rank_season")
    if season:  # order by points: the site's own place number can lag a little behind the points
        board = sorted(season, key=lambda x: -float(x.get("points") or 0))
        rank = next((n for n, x in enumerate(board, 1) if x.get("id") == cid), rank)
    s = {"t": time.time(), "at": c.get("at"), "rank": rank, "points": float(c.get("points") or 0),
         "m": {str(m["u"]): float(m["p"]) for m in ms}}
    lst = [x for x in snaps(cid) if s["t"] - x["t"] > 120] + [s]  # one per few minutes is enough
    db.put(f"war:{cid}", lst[-KEEP:])
    return s, c


def prev_snap(lst, now):
    """The snapshot to compare with: the newest one at least 30 minutes old (within 3 hours),
    else the oldest one at least 5 minutes old."""
    old = [s for s in lst if 1800 <= now - s["t"] <= 3 * 3600]
    if old:
        return old[-1]
    young = [s for s in lst if now - s["t"] >= 300]
    return young[0] if young else None


def unchanged(cur, prev):
    """True when the website hasn't updated the stats between these two readings (not merely an hour of +0)."""
    if not cur or not prev or not cur.get("m") or cur["m"] != prev.get("m"):
        return False
    at, before = cur.get("at"), prev.get("at")
    return not at or not before or at == before


def site_note(cur, prev):
    """A line for the message when the numbers need explaining because of the website, else ''."""
    at, before = (cur or {}).get("at"), (prev or {}).get("at")
    if unchanged(cur, prev):
        since = f" since <t:{int(at)}:t>" if at else ""
        return (f"⚠️ **The website didn't update the stats this hour.** petsuniverse.org hasn't changed them{since}, "
                "so everyone shows +0. The bot isn't broken: the points show up when the site updates.")
    if at and before and at - before > 5400:
        return (f"ℹ️ These gains cover about {round((at - before) / 3600)} hours, not one: "
                "the website didn't update in between.")
    return ""


def note_for(cid, cur):
    """site_note() for the card that compares `cur` with the clan's earlier readings."""
    if not cur:
        return ""
    start = war_start()
    lst = [s for s in snaps(cid) if (not start or s["t"] >= start - 120) and s["t"] < cur["t"] - 1]
    return site_note(cur, prev_snap(lst, cur["t"]))


def rows_for(c, lst, now, tz):
    ms = [m for m in (c.get("members") or []) if m.get("p") is not None]
    prev = prev_snap(lst, now)
    midnight = datetime.fromtimestamp(now, tz).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    today_s = next((s for s in lst if s["t"] >= midnight - 120 and now - s["t"] >= 60), None)
    shown = [(m.get("d") or m.get("n") or "?").lower() for m in ms]
    rows = []
    for m in ms:
        u, p = str(m["u"]), float(m["p"])
        disp, user = m.get("d") or m.get("n") or "?", m.get("n") or ""
        dup = shown.count(disp.lower()) > 1 and user  # alts share a display name: show the username
        r = {"u": u, "name": user if dup else disp, "user": user, "aka": disp if dup else "", "points": p,
             "hour": None, "today": None, "new": False}
        if prev:
            if u in prev["m"]:
                r["hour"] = max(0.0, p - prev["m"][u])
            else:
                r["new"] = True
        if today_s and u in today_s["m"]:
            r["today"] = max(0.0, p - today_s["m"][u])
        rows.append(r)
    rows.sort(key=lambda r: (r["hour"] is None, -(r["hour"] or 0), -r["points"]))
    for n, r in enumerate(rows, 1):
        r["rank"] = n
    return rows, prev


# ------------------------------------------------------------------ the card
def card_html(c, rows, prev, cur, tz, icon_url, heads, tag="⚔️ CLAN WAR", final=None):
    now = cur["t"] if cur else time.time()
    loc = datetime.fromtimestamp(now, tz)
    total = sum(r["hour"] for r in rows if r["hour"] is not None)
    have = any(r["hour"] is not None for r in rows)
    cells = []
    for r in rows:
        bg, fg = cc.MEDAL.get(r["rank"], ("#ffffff14", "#d7d7e3"))
        if r["hour"] is None:
            badge = '<span class="gn z">' + ("new" if r["new"] else "first check") + "</span>"
        elif r["hour"] > 0:
            badge = f'<span class="gn">+{e(sh(r["hour"]))}</span>'
        else:
            badge = '<span class="gn z">+0</span>'
        fire = " 🔥" if r["rank"] <= 3 and (r["hour"] or 0) > 0 else ""
        sub = (r["aka"] if r["aka"] else "@" + r["user"]) + (f' · +{sh(r["today"])} today' if r["today"] else "")
        u = heads.get(int(r["u"]))
        pic = (f'<img class="av" style="width:44px;height:44px" src="{e(u)}">' if u else
               f'<div class="av" style="width:44px;height:44px;font-size:18px">{e(r["name"][:1].upper())}</div>')
        cells.append(f'<div class="row{" first" if r["rank"] == 1 and (r["hour"] or 0) > 0 else ""}">'
                     f'<div class="rk" style="background:{bg};color:{fg}">{r["rank"]}</div>{pic}'
                     f'<div class="mid"><div class="nm">{e(r["name"])}{fire}</div><div class="sub">{e(sub)}</div></div>'
                     f'<div class="vr"><div class="val" style="font-size:22px">{e(sh(r["points"]))}<small>pts</small></div>{badge}</div></div>')
    n = (len(cells) + 1) // 2
    if prev:
        since = f"vs {datetime.fromtimestamp(prev['t'], tz):%Y-%m-%d %H:%M}"
    else:
        since = "first check · gains show from the next one"
    if unchanged(cur, prev):
        since = "⚠️ the website hasn't updated the stats, so no gains yet (not a bot problem)"
    img = f'<img src="{e(icon_url)}">' if icon_url else ""
    chip = f'<span class="gn">+{e(sh(total))}</span>' if have else ""
    place = ""
    if cur and cur.get("rank"):
        mv = ""
        if prev and prev.get("rank") and prev["rank"] != cur["rank"]:
            d = prev["rank"] - cur["rank"]
            mv = f' <span class="{"mvu" if d > 0 else "mvd"}">{"▲" if d > 0 else "▼"}{abs(d)}</span>'
        place = f'<span class="pl">#{cur["rank"]}</span>{mv}'
    foot = (f"Points gained +{sh(total)} · " if have else "") + f"{len(rows)} members · ranked by points gained"
    what = "MEMBERS"
    if final:
        what = "FINAL RESULT"
        since = f"{final.get('name') or 'The war'} has ended" + (f" · final place #{cur['rank']}" if cur and cur.get("rank") else "")
        foot = (f"Last hour +{sh(total)} · " if have else "") + f"{len(rows)} members · ranked by war points"
    stamp = f"{loc:%a %d %b} · {loc:%H:%M}" + (" UTC" if str(tz) == "UTC" else "")
    return cc.page(f'''<div class="card wide">
 <div class="top"><div class="tag">{e(tag)} · {what}</div><div class="when">{e(stamp)}</div></div>
 <div class="hd"><div><h1>{e(c["name"].upper())} · {what}</h1><div class="sb">{e(f"{loc:%Y-%m-%d %H:%M}")} · {e(since)}</div></div>
  <div class="cl"><div><div class="cn">{place} {e(c["name"])}</div><div class="cp">{e(sh(float(c.get("points") or 0)))} pts {chip}</div></div>{img}</div></div>
 <div class="cols" style="grid-template-rows:repeat({n},auto)">{"".join(cells)}</div>
 <div class="foot"><span>{e(foot)}</span><span>PetUniverse Tracker</span></div>
</div>''')


async def make_png(gid, cid, c, cur, tag="⚔️ CLAN WAR", final=None):
    tz = db.tz(gid)
    start = war_start()
    lst = [s for s in snaps(cid) if not start or s["t"] >= start - 120]  # this war only
    now = cur["t"] if cur else time.time()
    rows, prev = rows_for(c, [s for s in lst if s is not cur and s["t"] < now - 1], now, tz)
    if final:  # final standings: ranked by the war's points
        rows.sort(key=lambda r: -r["points"])
        for n, r in enumerate(rows, 1):
            r["rank"] = n
    heads = await pu.headshots([int(r["u"]) for r in rows])
    icon = (await pu.asset_icons([c.get("icon")])).get(int(c["icon"])) if c.get("icon") else None
    png = await render.render(card_html(c, rows, prev, cur, tz, icon, heads, tag, final), width=1240, card_width=1200)
    top = [r for r in rows if r["hour"]][:3]
    summary = ", ".join(f"{r['name']} +{sh(r['hour'])}" for r in top)
    return png, summary


async def post(bot, channel_id, png, text, when, content=None):
    ch = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)
    if png:  # a plain picture (no embed box): Discord shows it bigger
        await ch.send(content, file=discord.File(io.BytesIO(png), "war.png"))
    else:
        await ch.send(text)


# ------------------------------------------------------------------ the loop
class WarTracker:
    def __init__(self, bot):
        self.bot = bot

    async def round(self):
        rows = db.q("SELECT * FROM war")
        if not rows:
            return
        try:
            season = await pu.season_clans()
        except pu.SiteError:
            season = None
        old = db.get("war_battle")
        b = remember_battle(pu.BATTLE["b"])
        fin = next((x for x in (old, b) if x and phase(x) == "ended" and not db.get(f"war_final:{x['id']}")), None)
        if fin:  # the war just ended: one final card per clan, then quiet until the next war
            if time.time() - fin["end"] < FINAL_WITHIN_S:
                await self.final_round(rows, season, fin)
            db.put(f"war_final:{fin['id']}", time.time())
            STATUS["last_round"] = time.time()
            return
        if phase(b) in ("before", "ended"):  # between wars: nothing to post
            STATUS["last_round"] = time.time()
            return
        warboard.record(season, b)  # the whole ranking, for the trend picture
        by_clan = {}
        for r in rows:
            by_clan.setdefault(r["clan_id"], []).append(r)
        for cid, gs in by_clan.items():
            cur, c = await snapshot(cid, season)
            for g in gs:
                try:
                    if not cur:
                        nxt = (int(time.time()) // 3600 + 1) * 3600
                        await post(self.bot, g["channel_id"], None,
                                   f"⚠️ **{g['clan_name']}**: petsuniverse.org isn't showing the clan's stats right now "
                                   f"(website issue, not the bot). The war card will be back next hour, <t:{nxt}:t>.",
                                   time.time())
                        db.log_post(g["guild_id"], g["channel_id"], "⚠️ war (site down)", g["clan_name"])
                        continue
                    png, summary = await make_png(g["guild_id"], cid, c, cur)
                    await post(self.bot, g["channel_id"], png, f"⚔️ **{c['name']}** {summary}", cur["t"],
                               content=note_for(cid, cur) or None)
                    db.log_post(g["guild_id"], g["channel_id"], "⚔️ war",
                                f"{c['name']} #{cur.get('rank') or '?'}" + (f" · top: {summary}" if summary else ""), png)
                    tpng = await warboard.make_png(g["guild_id"], c, cur["t"]) if trend_on(g["guild_id"]) else None  # 2nd picture
                    if tpng:
                        await post(self.bot, g["channel_id"], tpng, "", cur["t"])
                        db.log_post(g["guild_id"], g["channel_id"], "📈 war trend", c["name"], tpng)
                except Exception as ex:
                    log.warning("war post to %s failed: %s", g["guild_id"], str(ex)[:150])
                    db.put(f"err:{g['guild_id']}", f"war post failed: {str(ex)[:150]}")
        STATUS["last_round"] = time.time()

    async def final_round(self, rows, season, fin):
        name = fin.get("name") or "The clan war"
        by_clan = {}
        for r in rows:
            by_clan.setdefault(r["clan_id"], []).append(r)
        for cid, gs in by_clan.items():
            last = (snaps(cid) or [{}])[-1]
            cur, c = await snapshot(cid, season)
            rank = (cur or last).get("rank")
            pts = float(c.get("points") or (cur or last).get("points") or 0)
            cname = c.get("name") or gs[0]["clan_name"]
            text = (f"🏁 **{name} is over!** **{cname}** finished " + (f"**#{rank}**" if rank else "the war") +
                    f" with **{sh(pts)}** points.")
            for g in gs:
                try:
                    png = None
                    if cur:
                        png, _ = await make_png(g["guild_id"], cid, c, cur, tag="🏁 CLAN WAR", final=fin)
                    if png:
                        await post(self.bot, g["channel_id"], png, text, cur["t"], content=text)
                    else:
                        await post(self.bot, g["channel_id"], None, text, time.time())
                    db.log_post(g["guild_id"], g["channel_id"], "🏁 war final", f"{cname} #{rank or '?'}", png)
                except Exception as ex:
                    log.warning("war final post to %s failed: %s", g["guild_id"], str(ex)[:150])
                    db.put(f"err:{g['guild_id']}", f"war final post failed: {str(ex)[:150]}")
        log.info("war: final cards posted for %s", name)

    async def run(self):
        await self.bot.wait_until_ready()
        try:  # know the war's schedule from the start (for /status and the dashboard)
            remember_battle(await pu.battle())
        except Exception:
            pass
        while not self.bot.is_closed():
            now = datetime.now(timezone.utc)
            nxt = (now + timedelta(hours=1)).replace(minute=0, second=15, microsecond=0)
            await asyncio.sleep((nxt - now).total_seconds())
            try:
                await self.round()
            except Exception:
                log.exception("war round failed")


MAX_CLANS = 5  # war clans per server


def trend_on(gid):
    """The second picture (last 24 hours) is on by default; /war trend turns it off per server."""
    return db.get(f"war_trend:{gid}", True)


def status_line(gid):
    rows = db.q("SELECT * FROM war WHERE guild_id=? ORDER BY clan_name", gid)
    if not rows:
        return "⚔️ Clan war: off · `/war add`"
    t = STATUS["last_round"]
    clans = ", ".join(f"**{r['clan_name']}** → <#{r['channel_id']}>" for r in rows)
    ph = phase_text()
    return (f"⚔️ Clan war (every hour): {clans}" + (f" · last <t:{int(t)}:R>" if t else "") +
            f" · 📈 trend picture {'on' if trend_on(gid) else 'off'}" +
            (f"\n   {'⏸️' if phase(db.get('war_battle')) != 'on' else '🟢'} {ph}" if ph else ""))


async def current(cid):
    """(clan page, snapshot-like dict for now) for a card that isn't saved (tests)."""
    c = await pu.clan_fresh(cid)
    if not c.get("members"):
        return c, None
    try:
        season = await pu.season_clans()
    except pu.SiteError:
        season = None
    rank = c.get("rank_season")
    if season:
        board = sorted(season, key=lambda x: -float(x.get("points") or 0))
        rank = next((n for n, x in enumerate(board, 1) if x.get("id") == cid), rank)
    return c, {"t": time.time(), "rank": rank, "points": float(c.get("points") or 0), "m": {}}


# ------------------------------------------------------------------ commands
def setup(bot):
    from hatches import can_post
    tracker = WarTracker(bot)
    g = app_commands.Group(name="war", description="Hourly clan war cards for one or more clans",
                           default_permissions=discord.Permissions(manage_guild=True), guild_only=True)

    async def ac_tracked(i: discord.Interaction, cur: str):
        rows = db.q("SELECT clan_id, clan_name FROM war WHERE guild_id=? ORDER BY clan_name", i.guild_id)
        return [app_commands.Choice(name=r["clan_name"], value=r["clan_id"])
                for r in rows if cur.lower() in r["clan_name"].lower()][:25]

    def find_tracked(gid, text):
        return db.q("SELECT * FROM war WHERE guild_id=? AND (clan_id=? OR lower(clan_name)=lower(?))", gid, text, text)

    @g.command(name="add", description="Add a clan: its war card is posted every hour (up to 5 clans)")
    @app_commands.describe(clan="The clan's name or tag, as on petsuniverse.org/clans", channel="Where its card is posted")
    async def add(i: discord.Interaction, clan: str, channel: discord.TextChannel):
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
        have = db.q("SELECT clan_id, clan_name FROM war WHERE guild_id=?", i.guild_id)
        again = any(r["clan_id"] == c["id"] for r in have)
        if not again and len(have) >= MAX_CLANS:
            names = ", ".join(r["clan_name"] for r in have)
            return await i.followup.send(f"This server already follows {MAX_CLANS} clans ({names}). "
                                         f"Remove one first with `/war remove`.")
        db.x("INSERT OR REPLACE INTO war VALUES (?,?,?,?)", i.guild_id, c["id"], c["name"], channel.id)
        cur, _ = await snapshot(c["id"])
        note = "" if cur else "\n⚠️ The site shows no member list for this clan right now; the card starts when it's back."
        what = "now goes to" if again else "is posted every hour (at :00) in"
        others = [r["clan_name"] for r in have if r["clan_id"] != c["id"]]
        also = f"\nAlso followed here: {', '.join(others)}." if others else ""
        if phase(db.get("war_battle")) in ("before", "ended"):
            also += f"\n⏸️ {phase_text()}. The hourly cards start by themselves when it begins."
        await i.followup.send(f"✅ The war card of **{c['name']}** [{c['tag']}] {what} {channel.mention}. "
                              f"Gains show from the first full hour.{note}{also}\n"
                              f"Times use the server's time zone: `/timezone` (now **{db.tz(i.guild_id)}**).")

    @g.command(name="remove", description="Remove one clan from the war tracker")
    @app_commands.describe(clan="The clan to remove")
    async def remove(i: discord.Interaction, clan: str):
        r = find_tracked(i.guild_id, clan)
        if not r:
            return await i.response.send_message(f"**{clan}** isn't followed here. `/war list` shows what is.",
                                                 ephemeral=True)
        db.x("DELETE FROM war WHERE guild_id=? AND clan_id=?", i.guild_id, r[0]["clan_id"])
        await i.response.send_message(f"✅ Removed **{r[0]['clan_name']}**: no more war cards for it.", ephemeral=True)

    remove.autocomplete("clan")(ac_tracked)

    @g.command(name="list", description="The clans this server follows in the war tracker")
    async def list_(i: discord.Interaction):
        rows = db.q("SELECT * FROM war WHERE guild_id=? ORDER BY clan_name", i.guild_id)
        if not rows:
            return await i.response.send_message("No clans yet. Add one with `/war add`.", ephemeral=True)
        lines = [f"**⚔️ War tracker** ({len(rows)}/{MAX_CLANS})"] + \
                [f"• **{r['clan_name']}** → <#{r['channel_id']}>" for r in rows]
        await i.response.send_message("\n".join(lines), ephemeral=True)

    @g.command(name="test", description="Show the war card now, right here (one clan, or all if you leave it empty)")
    @app_commands.describe(clan="Leave empty for all followed clans")
    async def test(i: discord.Interaction, clan: str | None = None):
        rows = find_tracked(i.guild_id, clan) if clan else \
            db.q("SELECT * FROM war WHERE guild_id=? ORDER BY clan_name", i.guild_id)
        if not rows:
            msg = f"**{clan}** isn't followed here." if clan else "Add a clan first with `/war add`."
            return await i.response.send_message(msg, ephemeral=True)
        await i.response.defer()  # the answer (the pictures) goes in this channel
        if phase(db.get("war_battle")) in ("before", "ended"):
            await i.followup.send(f"⏸️ {phase_text()}. No hourly cards until then; "
                                  "the hourly cards start by themselves when it begins. Here's the card as it is now:")
        for r in rows:
            c, cur = await current(r["clan_id"])
            if not cur:
                await i.followup.send(f"⚔️ **{r['clan_name']}**: the site shows no member list right now. Try again in a bit.")
                continue
            png, summary = await make_png(i.guild_id, r["clan_id"], c, cur, tag="🧪 TEST")
            note = f"🧪 Test post · the hourly cards go to <#{r['channel_id']}>"
            if png:
                await i.followup.send(note, file=discord.File(io.BytesIO(png), "war.png"))
            else:
                await i.followup.send(f"{note}\n⚔️ **{c['name']}** {summary}")
            db.log_post(i.guild_id, i.channel_id, "🧪 war test", c["name"], png)
            tpng = await warboard.make_png(i.guild_id, c, tag="🧪 TEST") if trend_on(i.guild_id) else None
            if not trend_on(i.guild_id):
                await i.followup.send("📈 The trend picture is off on this server (`/war trend on` to turn it on).")
            elif tpng:
                await i.followup.send(file=discord.File(io.BytesIO(tpng), "war-trend.png"))
                db.log_post(i.guild_id, i.channel_id, "🧪 war trend", c["name"], tpng)
            else:  # no real history yet (no war running): show an example so the picture can be seen
                ex = await warboard.make_example(i.guild_id, c)
                note = ("📈 **Example of the second picture** (simulated history, because no war has been running). "
                        "In a war it is posted right after each hourly card, like this.")
                if ex:
                    await i.followup.send(note, file=discord.File(io.BytesIO(ex), "war-trend.png"))
                    db.log_post(i.guild_id, i.channel_id, "🧪 war trend (example)", c["name"], ex)
                else:
                    await i.followup.send("📈 The trend picture shows up once the bot has seen two hourly rounds of a war "
                                          "(it starts with the war and grows to the last 24 hours).")

    test.autocomplete("clan")(ac_tracked)

    @g.command(name="trend", description="Turn the second picture after each hourly card (last 24 hours graph) on or off")
    @app_commands.describe(mode="on (the default) or off")
    @app_commands.choices(mode=[app_commands.Choice(name="on", value="on"), app_commands.Choice(name="off", value="off")])
    async def trend(i: discord.Interaction, mode: app_commands.Choice[str]):
        on = mode.value == "on"
        db.put(f"war_trend:{i.guild_id}", on)
        await i.response.send_message(
            "✅ The trend picture (last 24 hours, the clans next to yours) is **on**: it's posted right after each hourly card."
            if on else "✅ The trend picture is **off**. Only the hourly member card is posted. `/war trend on` brings it back.",
            ephemeral=True)

    bot.tree.add_command(g)
    return tracker
