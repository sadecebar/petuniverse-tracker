"""The rubies picture for ONE tracked player: a full card (place, rates, last 24 hours, the players
right above and below on the leaderboard) instead of a one-row table."""
import html
import logging
import math
import time
from datetime import datetime, timedelta

import db
import pu
import rubies as R
import rubycard

log = logging.getLogger("rubies")


def eta(h):
    """Hours -> '5h 20m' / '3d 4h'."""
    if h >= 48:
        return f"{int(h // 24)}d {int(h % 24)}h"
    return R.dur(h)


def pick(h, hours, slack=75 * 60, min_span=3600):
    """The older snapshot closest to `hours` ago, or the oldest one if history is shorter than that."""
    at, older = h[-1][0], h[:-1]
    want = at - hours * 3600
    best = min(older, key=lambda x: abs(x[0] - want), default=None)
    if best and abs(best[0] - want) <= slack:
        return best
    if older and at - older[0][0] >= min_span:
        return older[0]
    return None


def next_milestone(v):
    """The next round number above v: 63.1B -> 70B."""
    if v <= 0:
        return None
    step = 10 ** math.floor(math.log10(v))
    return (math.floor(v / step) + 1) * step


async def board_now(max_age=3 * 3600):
    """(board time, rows [[uid, name, rubies]...]) the newest we have, or (None, [])."""
    lst = db.get("rub_board", [])
    if lst and time.time() - lst[-1][0] < max_age:
        return lst[-1][0], lst[-1][1]
    try:
        at, rows = await R.fetch_board()
        return at, rows
    except pu.SiteError:
        return (lst[-1][0], lst[-1][1]) if lst else (None, [])


def days(h, tz, now):
    """[(weekday, gain)] for the finished days we have both ends of, oldest first (up to 6)."""
    out = []
    today0 = datetime.fromtimestamp(now, tz).replace(hour=0, minute=0, second=0, microsecond=0)
    for k in range(6, 0, -1):
        a, b = today0 - timedelta(days=k), today0 - timedelta(days=k - 1)

        def at_(t):
            s = min(h, key=lambda x: abs(x[0] - t.timestamp()), default=None)
            return s if s and abs(s[0] - t.timestamp()) <= 75 * 60 else None
        sa, sb = at_(a), at_(b)
        if sa and sb and sb[0] > sa[0]:
            out.append((a.strftime("%a"), sb[1] - sa[1]))
    return out


async def analyse(gid, uid, name):
    tz = db.tz(gid)
    h = R.hist(uid)
    if not h:
        return None
    at, v, _pl, nm = h[-1]
    r = {"uid": uid, "name": nm or name, "value": v, "at": at, "tz": tz}
    row = R.row_for(uid, name, tz) or {}
    r["rate4"], r["hours4"], r["today"], r["label"] = row.get("rate"), row.get("hours"), row.get("today"), row.get("label")
    old4 = pick(h, R.WINDOW_H)
    if old4:
        r["gain4"] = v - old4[1]
    old24 = pick(h, 24, slack=90 * 60, min_span=6 * 3600)
    if old24 and at > old24[0] + 600:
        hrs = (at - old24[0]) / 3600
        r.update(gain24=v - old24[1], hours24=hrs, rate24=(v - old24[1]) / hrs)
    pts = [(x[0], x[1]) for x in h if x[0] >= at - 24.6 * 3600]
    buckets = {}  # one bar per clock hour: all gains ending in that hour, as a per-hour rate
    for a_, b in zip(pts, pts[1:]):
        if b[0] - a_[0] < 20 * 60:
            continue
        k = datetime.fromtimestamp(b[0], tz).replace(minute=0, second=0, microsecond=0)
        g, hh = buckets.get(k, (0.0, 0.0))
        buckets[k] = (g + b[1] - a_[1], hh + (b[0] - a_[0]) / 3600)
    r["bars"] = [(k.strftime("%H"), g / hh) for k, (g, hh) in sorted(buckets.items())]
    r["days"] = days(h, tz, at)
    # the player page: multiplier, clan, place on the rubies board
    try:
        d = await pu.player(uid)
    except pu.SiteError:
        d = {}
    p = d.get("player") or {}
    r["mult"] = (p.get("stats") or {}).get("RubiesMultiplier")
    r["clan"] = d.get("clan") if isinstance(d.get("clan"), dict) else None
    r["display"] = p.get("display")
    place = (p.get("ranks") or {}).get("RubiesInfo")
    # leaderboard neighbours, with their own speed from the board saved ~4 h ago
    bat, rows = await board_now()
    idx = next((i for i, x in enumerate(rows) if int(x[0]) == int(uid)), None)
    if idx is not None:
        place = idx + 1
    r["place"] = place
    if old4 and place is not None and h[-1][2] and old4[2]:
        r["moved"] = old4[2] - h[-1][2]
    r["moved_h"] = (at - old4[0]) / 3600 if old4 else None
    r["above"] = r["below"] = None
    if idx is not None:
        mine = rows[idx][2]
        olds = [b for b in db.get("rub_board", []) if bat and b[0] < bat - 600]
        want = (bat or at) - (r["moved_h"] or R.WINDOW_H) * 3600
        ob = min(olds, key=lambda b: abs(b[0] - want), default=None)
        if ob and abs(ob[0] - want) > 90 * 60:
            ob = None
        oldv = {int(x[0]): x[2] for x in ob[1]} if ob else {}
        hrs = (bat - ob[0]) / 3600 if ob else None

        def nb(i):
            if not 0 <= i < len(rows):
                return None
            u, n, val = rows[i]
            rate = (val - oldv[int(u)]) / hrs if ob and int(u) in oldv and hrs else None
            return {"rank": i + 1, "uid": int(u), "name": n, "value": val, "gap": abs(val - mine), "rate": rate}
        r["above"], r["below"] = nb(idx - 1), nb(idx + 1)
    return r


EXTRA_CSS = """
.card.wide{width:820px}
.hero .tot{font-size:46px}
.cl{display:flex;align-items:center;gap:8px;margin-top:6px;font-size:15px;font-weight:700;color:#c9b3ba}
.cl img{width:26px;height:26px;object-fit:contain}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;position:relative}
.grid3 .tile .v{font-size:27px}
.chart.tall{height:128px;gap:4px;padding:10px 12px 0}
.chart.tall .col span{font-size:10px}
.days{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;position:relative}
.dy{background:#ffffff0a;border:1px solid #ffffff12;border-radius:16px;padding:10px 8px;text-align:center}
.dy .k{font-size:12px;font-weight:800;letter-spacing:.1em;color:#a8969c;text-transform:uppercase}
.dy .v{font-size:19px;font-weight:800;margin-top:2px;color:#fb7185}
.dy.now{background:rgba(244,63,94,.12);border-color:rgba(244,63,94,.4)}
"""


async def build(gid, uid, name, tag="💎 RUBIES"):
    r = await analyse(gid, uid, name)
    if not r:
        return None
    e = lambda x: html.escape(str(x))
    S = R.short
    ids = [uid] + [x["uid"] for x in (r["above"], r["below"]) if x]
    heads = await pu.headshots(ids)
    pic = lambda u, cls="": (f'<img class="{cls}" src="{e(heads[u])}">' if heads.get(u) else f'<div class="{cls or "ph"}"></div>')
    clan = ""
    if r["clan"]:
        icon = None
        if r["clan"].get("icon"):
            try:
                icon = (await pu.asset_icons([r["clan"]["icon"]])).get(int(r["clan"]["icon"]))
            except Exception:
                icon = None
        tagt = f' [{e(r["clan"]["tag"])}]' if r["clan"].get("tag") else ""
        clan = (f'<div class="cl">' + (f'<img src="{e(icon)}" onerror="this.style.visibility=&quot;hidden&quot;">' if icon else "")
                + f'<span>{e(r["clan"].get("name") or "")}{tagt}</span></div>')
    mv = ""
    if r.get("moved") is not None and r.get("moved_h"):
        d = r["moved"]
        mv = (f'<div class="mv up">▲{d} in {R.dur(r["moved_h"])}</div>' if d > 0 else
              f'<div class="mv dn">▼{-d} in {R.dur(r["moved_h"])}</div>' if d < 0 else '<div class="mv eq">same place</div>')
    place = f'#{r["place"]}' if r["place"] else "–"
    # tiles: speed, today, last 24 h, daily pace, multiplier, next round number
    t = []
    if r["rate4"] is not None:
        t.append(("main", "Per hour", S(r["rate4"]) + "/h",
                  f'{S(r["gain4"], True)} in {R.dur(r["hours4"])}' if r.get("gain4") is not None else f'last {R.dur(r["hours4"])}'))
    else:
        t.append(("", "Per hour", "…", "needs a few hours of history"))
    if r["today"] is not None:
        t.append(("main", "Today", S(r["today"], True), r["label"]))
    else:
        t.append(("", "Today", "…", "starts after the next check"))
    if r.get("gain24") is not None:
        t.append(("", f"Last {R.dur(min(r['hours24'], 24))}" if r["hours24"] < 23.5 else "Last 24h", S(r["gain24"], True),
                  f'average {S(r["rate24"])}/h'))
    else:
        t.append(("", "Last 24h", "…", "needs a few hours of history"))
    rate = r.get("rate24") if r.get("rate24") is not None else r["rate4"]
    t.append(("", "Per day", (S(rate * 24) + "/day") if rate is not None else "…",
              ("at the " + ("24 h" if r.get("rate24") is not None else f"{R.dur(r['hours4'])}") + " pace") if rate is not None else "needs history"))
    t.append(("", "Rubies multiplier", f"x{r['mult']:.2f}".rstrip("0").rstrip(".") if r.get("mult") else "…", "from the player's stats"))
    ms = next_milestone(r["value"])
    if ms and rate and rate > 0:
        t.append(("", f"Next {S(ms)}", "in " + eta((ms - r["value"]) / rate), f'{S(ms - r["value"])} to go'))
    else:
        t.append(("", f"Next {S(ms)}" if ms else "Next goal", "…", "needs a positive pace"))
    grid = "".join(f'<div class="tile {c}"><div class="k">{e(k)}</div><div class="v">{e(v)}</div><div class="s">{e(s)}</div></div>'
                   for c, k, v, s in t)
    chart = ""
    bars = r["bars"][-24:]
    if len(bars) >= 2:
        top = max(max(g for _, g in bars), 1)
        avg = sum(g for _, g in bars) / len(bars)
        chart = (f'<h2>📊 Rubies per hour · last {len(bars)}h</h2><div class="chart tall">' +
                 "".join(f'<div class="col"><i style="height:{max(3, int(max(g, 0) / top * 88))}px"></i><span>{h_}</span></div>'
                         for h_, g in bars) +
                 f'</div><div class="note">Best hour {S(max(g for _, g in bars))} · average {S(avg)}/h</div>')
    dys = ""
    if r["days"]:
        cells = [f'<div class="dy"><div class="k">{e(w)}</div><div class="v">{e(S(g, True))}</div></div>' for w, g in r["days"]]
        if r["today"] is not None:
            cells.append(f'<div class="dy now"><div class="k">Today</div><div class="v">{e(S(r["today"], True))}</div></div>')
        dys = f'<h2>📅 Rubies per day</h2><div class="days">{"".join(cells)}</div>'
    nbs = []
    for lbl, x in (("⬆️ Next up", r["above"]), ("⬇️ Behind you", r["below"])):
        if not x:
            continue
        up = lbl.startswith("⬆")
        rt = f'{S(x["rate"])}/h' if x.get("rate") is not None else "speed: no data yet"
        catch = ""
        if r["rate4"] is not None and x.get("rate") is not None:
            if up and r["rate4"] > x["rate"]:
                catch = f" · you pass them in ~{eta(x['gap'] / (r['rate4'] - x['rate']))}"
            elif not up and x["rate"] > r["rate4"]:
                catch = f" · they pass you in ~{eta(x['gap'] / (x['rate'] - r['rate4']))}"
        nbs.append(f'<div class="nb">{pic(x["uid"])}<div class="t"><b>#{x["rank"]} {e(x["name"])}</b>'
                   f'<small>{e(lbl)} · {S(x["gap"])} {"ahead" if up else "behind"}{e(catch)}</small></div>'
                   f'<div class="r">{e(rt)}</div></div>')
    nb_html = f'<h2>👥 Around you</h2><div class="nbs">{"".join(nbs)}</div>' if nbs else ""
    loc = datetime.fromtimestamp(r["at"], r["tz"])
    stamp = f"{loc:%a %d %b · %H:%M}" + (" UTC" if str(r["tz"]) == "UTC" else "")
    shown = r["name"] if not r.get("display") or r["display"] == r["name"] else f'{r["display"]}'
    sub = f'<div class="u" style="color:#b5a1a8;font-size:15px;font-weight:600">@{e(r["name"])}</div>' if shown != r["name"] else ""
    age = time.time() - r["at"]
    stale = (f'<div class="note" style="margin:-6px 0 12px">⚠️ The site last updated this player {R.dur(age / 3600) if age < 48 * 3600 else eta(age / 3600)} ago, '
             f'so these numbers can be behind.</div>') if age > 3 * 3600 else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{rubycard.CSS}{rubycard.ACC_CSS}{EXTRA_CSS}</style></head><body><div class="card wide">
<div class="top"><div class="tag">{e(tag)} · PLAYER</div><div class="when">{e(stamp)}</div></div>
<div class="hero">{pic(uid, 'av')}<div class="who"><div class="nm">{e(shown)}</div>{sub}{clan}
<div class="tot">{e(S(r['value']))}<small>💎 rubies</small></div></div>
<div class="rk"><div class="l">PLACE</div><div class="n">{e(place)}</div>{mv}</div></div>
{stale}<div class="grid3">{grid}</div>{chart}{dys}{nb_html}
<div class="foot"><span>Rubies leaderboard · checked every hour</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""
