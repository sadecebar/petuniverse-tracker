"""The clan trend picture, posted after the hourly war card: how the clan did this hour, a graph of the last
24 hours against the clans next to it, and who is closing in or pulling away.

Every hourly round stores the whole season ranking (clan -> place, points) for the current war; the
picture is drawn from that history. It starts when a war starts, so the graph grows from a few hours to 24.
"""
import html
import time
from datetime import datetime, timedelta

import clancard as cc
import db
import pu
import render

e, sh = cc.e, cc.sh
KEEP_S = 36 * 3600      # history kept
WINDOW_S = 24 * 3600    # history drawn
MIN_GAP_S = 1200        # two stored rounds closer than this are one
NEIGHBOURS = 4          # clans drawn next to ours (2 above and 2 below when possible)
ACCENT = "#38bdf8"
RIVAL = ["#fbbf24", "#fb7185", "#a3e635", "#c084fc"]


# ------------------------------------------------------------------ history
def record(season, battle, now=None):
    """Store this round's ranking of the clan war (called once per hourly round, during a war)."""
    from war import phase
    now = now or time.time()
    if not season or not battle or not battle.get("id") or phase(battle) != "on":
        return
    board = db.get("war_board") or {}
    if board.get("war") != battle["id"]:
        board = {"war": battle["id"], "e": [], "clans": {}}
    ranked = sorted(season, key=lambda c: -float(c.get("points") or 0))
    ent = {"t": now, "c": {c["id"]: [n, float(c.get("points") or 0)] for n, c in enumerate(ranked, 1)}}
    es = board["e"]
    if es and now - es[-1]["t"] < MIN_GAP_S:
        es[-1] = ent
    else:
        es.append(ent)
    board["e"] = [x for x in es if now - x["t"] <= KEEP_S]
    for c in ranked:
        board["clans"][c["id"]] = {"n": c.get("name"), "g": c.get("tag"), "i": c.get("icon")}
    db.put("war_board", board)


def analyse(cid, now=None, board=None):
    """Numbers for one clan from the stored history, or None when there are fewer than two rounds."""
    board = board or db.get("war_board")
    if not board:
        return None
    now = now or time.time()
    es = [x for x in board["e"] if cid in x["c"] and now - x["t"] <= WINDOW_S + 1800]
    if len(es) < 2:
        return None
    first, last = es[0], es[-1]
    rank, pts = last["c"][cid]
    # the clans next to ours: up to 2 above and 2 below, filled up from the other side at the top or bottom
    by_rank = sorted(last["c"].items(), key=lambda kv: kv[1][0])
    me = next(n for n, (k, _v) in enumerate(by_rank) if k == cid)
    above = [k for k, _v in by_rank[max(0, me - 2):me]]
    below = [k for k, _v in by_rank[me + 1:me + 3]]
    if len(above) < 2:
        below = [k for k, _v in by_rank[me + 1:me + 1 + NEIGHBOURS - len(above)]]
    elif len(below) < 2:
        above = [k for k, _v in by_rank[max(0, me - (NEIGHBOURS - len(below))):me]]
    near = above + below

    def gain(k, since):
        return last["c"][k][1] - since["c"][k][1] if k in since["c"] else None

    base = min(es[:-1], key=lambda x: abs(last["t"] - x["t"] - 3600))
    if abs(last["t"] - base["t"] - 3600) > 1800:
        base = es[-2]
    hour = pts - base["c"][cid][1]
    span_h = max((last["t"] - first["t"]) / 3600, 0.01)
    day = pts - first["c"][cid][1]
    e3 = [x for x in es if last["t"] - x["t"] <= 3.2 * 3600]
    since3 = e3[0] if len(e3) >= 2 else base
    mine3 = pts - since3["c"][cid][1]
    series = []
    for k in [cid] + near:
        series.append({"id": k, "pts": [(x["t"], x["c"][k][1] - first["c"][k][1]) for x in es if k in x["c"] and k in first["c"]]})
    bars = [(b["t"], (b["c"][cid][1] - a["c"][cid][1]) / max((b["t"] - a["t"]) / 3600, 0.25)) for a, b in zip(es, es[1:])]
    rivals = []
    for k in near:
        g3 = gain(k, since3)
        rivals.append({"id": k, "rank": last["c"][k][0], "pts": last["c"][k][1], "gap": last["c"][k][1] - pts,
                       "hour": gain(k, base), "day": gain(k, first), "d3": None if g3 is None else g3 - mine3})
    return {"t": last["t"], "first_t": first["t"], "rank": rank, "pts": pts, "hour": hour, "day": day, "span_h": span_h,
            "avg": day / span_h, "rank_move": first["c"][cid][0] - rank, "series": series, "bars": bars,
            "rivals": rivals, "clans": board["clans"], "n": len(es), "hour_span_h": (last["t"] - base["t"]) / 3600}


# ------------------------------------------------------------------ the picture
CSS = """
.sv{display:block;width:100%;height:auto}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:6px;position:relative}
.tile{background:#ffffff0a;border:1px solid #ffffff12;border-radius:18px;padding:12px 16px}
.tile .k{font-size:12px;color:#9aaba4;font-weight:700;letter-spacing:.1em;text-transform:uppercase}
.tile .v{font-size:30px;font-weight:800;margin-top:2px;white-space:nowrap}
.tile .s{font-size:13px;color:#9aaba4;font-weight:600;margin-top:1px}
.tile.main{background:rgba(56,189,248,.12);border-color:rgba(56,189,248,.45)}
.tile.main .v{color:#38bdf8}
.card .up{color:#4ade80;font-size:inherit;font-weight:800}.card .dn{color:#f87171;font-size:inherit;font-weight:800}
.charts{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,4fr);gap:12px;margin-top:12px;position:relative}
.panel{background:#ffffff08;border:1px solid #ffffff10;border-radius:18px;padding:12px 14px 6px}
.panel h3{font-size:13px;font-weight:800;letter-spacing:.12em;color:#9fc7b6;text-transform:uppercase;margin-bottom:4px}
.close{margin-top:12px;position:relative}
.cr{display:grid;grid-template-columns:44px 40px 1fr 130px 130px 110px 130px 170px;align-items:center;gap:10px;
 padding:8px 14px;border-radius:14px;margin-top:5px;background:#ffffff0a;border:1px solid #ffffff10;font-size:16px;font-weight:600}
.cr.hd2{background:none;border:0;padding-top:0;padding-bottom:0;font-size:12px;color:#7d9088;letter-spacing:.1em;text-transform:uppercase;font-weight:700;margin-top:10px}
.cr.me{background:rgba(56,189,248,.14);border:1.5px solid rgba(56,189,248,.65)}
.cr .n{font-weight:800}.cr .nm{display:block;font-size:16px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cr .r{text-align:right;white-space:nowrap}
.cr img{width:34px;height:34px;border-radius:9px;object-fit:cover}
.chip2{font-size:13px;font-weight:800;padding:3px 10px;border-radius:99px;white-space:nowrap;text-align:center}
.chip2.good{color:#4ade80;background:rgba(74,222,128,.14);border:1px solid rgba(74,222,128,.45)}
.chip2.bad{color:#f87171;background:rgba(248,113,113,.14);border:1px solid rgba(248,113,113,.45)}
.chip2.flat{color:#cfe3da;background:#ffffff10;border:1px solid #ffffff22}
"""


def _ax(v):
    """Short axis number: 112.50M -> 112.5M, 40.00M -> 40M."""
    t = sh(v)
    num = t.rstrip("KMBTQaiSxpOcNoD")
    suf = t[len(num):]
    return (num.rstrip("0").rstrip(".") if "." in num else num) + suf


def _tl(ts, tz):
    return datetime.fromtimestamp(ts, tz)


def _nice_max(v):
    if v <= 0:
        return 1.0
    import math
    ex = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * ex:
            return m * ex
    return 10 * ex


def _xticks(t0, t1, tz):
    span_h = (t1 - t0) / 3600
    step = 1 if span_h <= 6 else 2 if span_h <= 12 else 4 if span_h <= 26 else 6
    d = _tl(t0, tz).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    while d.hour % step:
        d += timedelta(hours=1)
    out = []
    while d.timestamp() < t1 - 600:
        out.append(d)
        d += timedelta(hours=step)
    return out


def line_chart(a, colors, tags, tz, w=720, h=300):
    ml, mr, mt, mb = 78, 150, 14, 32
    pw, ph = w - ml - mr, h - mt - mb
    t0, t1 = a["first_t"], a["t"]
    ymax = _nice_max(max((p[1] for s in a["series"] for p in s["pts"]), default=1) * 1.04)
    X = lambda t: ml + (t - t0) / max(t1 - t0, 1) * pw
    Y = lambda v: mt + ph - v / ymax * ph
    g = []
    for i in range(5):
        v = ymax * i / 4
        g.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#ffffff14"/>'
                 f'<text x="{ml - 10}" y="{Y(v) + 5:.1f}" fill="#7d9088" font-size="14" font-weight="600" text-anchor="end">'
                 f'{"0" if i == 0 else "+" + e(_ax(v))}</text>')
    for d in _xticks(t0, t1, tz):
        x = X(d.timestamp())
        g.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{mt}" y2="{mt + ph}" stroke="#ffffff0a"/>'
                 f'<text x="{x:.1f}" y="{h - 10}" fill="#7d9088" font-size="14" font-weight="600" text-anchor="middle">{d:%H:%M}</text>')
    ends = []
    order = sorted(a["series"], key=lambda s: s["id"] == a["me"])  # ours is drawn last, on top
    for s in order:
        if len(s["pts"]) < 2:
            continue
        me = s["id"] == a["me"]
        pts = " ".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in s["pts"])
        col = colors[s["id"]]
        if me:
            g.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-opacity=".28" stroke-width="12" stroke-linejoin="round" stroke-linecap="round"/>')
        g.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{5 if me else 3}" stroke-linejoin="round" stroke-linecap="round"/>')
        lx, ly = s["pts"][-1]
        g.append(f'<circle cx="{X(lx):.1f}" cy="{Y(ly):.1f}" r="{6 if me else 4.5}" fill="{col}"/>')
        ends.append([Y(ly), s["id"], ly])
    ends.sort()
    for n in range(1, len(ends)):  # keep the end labels apart
        if ends[n][0] - ends[n - 1][0] < 22:
            ends[n][0] = ends[n - 1][0] + 22
    for y, k, v in ends:
        me = k == a["me"]
        g.append(f'<text x="{ml + pw + 14}" y="{y + 5:.1f}" fill="{colors[k]}" font-size="{17 if me else 15}" font-weight="800">'
                 f'{e(tags[k])} <tspan fill="#cfe3da" font-weight="600" font-size="14">+{e(sh(v))}</tspan></text>')
    return f'<svg class="sv" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(g)}</svg>'


def bar_chart(a, tz, w=440, h=300):
    bars = a["bars"][-24:]
    ml, mr, mt, mb = 52, 12, 14, 32
    pw, ph = w - ml - mr, h - mt - mb
    top = _nice_max(max((v for _t, v in bars), default=1) * 1.08)
    Y = lambda v: mt + ph - max(0, v) / top * ph
    slot = pw / max(len(bars), 1)
    g = []
    for i in range(5):
        v = top * i / 4
        g.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#ffffff14"/>'
                 f'<text x="{ml - 8}" y="{Y(v) + 5:.1f}" fill="#7d9088" font-size="14" font-weight="600" text-anchor="end">'
                 f'{"0" if i == 0 else e(_ax(v))}</text>')
    avg = sum(v for _t, v in bars) / max(len(bars), 1)
    for n, (t, v) in enumerate(bars):
        bh = max(2, ph - (Y(v) - mt))
        last = n == len(bars) - 1
        g.append(f'<rect x="{ml + n * slot + slot * .15:.1f}" y="{mt + ph - bh:.1f}" width="{slot * .7:.1f}" height="{bh:.1f}" rx="4" '
                 f'fill="{ACCENT if last else "#2b7fa3"}"/>')
    g.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(avg):.1f}" y2="{Y(avg):.1f}" stroke="#fbbf24" stroke-width="2" stroke-dasharray="6 5"/>'
             f'<text x="{ml + pw}" y="{Y(avg) - 7:.1f}" fill="#fbbf24" stroke="#0e1417" stroke-width="5" paint-order="stroke" font-size="14" font-weight="800" text-anchor="end">avg +{e(sh(avg))}</text>')
    if bars:
        for n in sorted({0, len(bars) // 2, len(bars) - 1}):
            g.append(f'<text x="{ml + n * slot + slot / 2:.1f}" y="{h - 10}" fill="#7d9088" font-size="14" font-weight="600" '
                     f'text-anchor="middle">{_tl(bars[n][0], tz):%H:%M}</text>')
    return f'<svg class="sv" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(g)}</svg>'


def _trend(r):
    """(text, css class) for a clan next to ours, from how its last ~3 hours compare with ours."""
    d3 = r["d3"]
    if d3 is None:
        return "–", "flat"
    small = abs(d3) < max(abs(r["gap"]) * 0.01, 50)
    if small:
        return "level with us", "flat"
    if r["gap"] > 0:  # ahead of us
        return ("pulling away", "bad") if d3 > 0 else ("we're closing in", "good")
    return ("closing in on us", "bad") if d3 > 0 else ("falling behind", "good")


def build_html(c, a, icons, tz, tag="⚔️ CLAN WAR", note=None):
    me = c["id"]
    a["me"] = me
    clans = a["clans"]
    tags = {k: (clans.get(k) or {}).get("g") or "?" for k in [s["id"] for s in a["series"]]}
    colors = {me: ACCENT}
    for n, r in enumerate(a["rivals"]):
        colors[r["id"]] = RIVAL[n % len(RIVAL)]
    loc = _tl(a["t"], tz)
    rm = a["rank_move"]
    move = (f'<span class="up">▲ {rm}</span>' if rm > 0 else f'<span class="dn">▼ {-rm}</span>' if rm < 0 else "")
    span_txt = "24h" if a["span_h"] >= 23 else f"{a['span_h']:.0f}h" if a["span_h"] >= 2 else "so far"
    hour_vs = ""
    if a["avg"] > 0 and a["n"] > 3:
        ratio = a["hour"] / (a["avg"] * a["hour_span_h"])
        hour_vs = (f'<span class="up">▲ above your average</span>' if ratio > 1.1 else
                   f'<span class="dn">▼ below your average</span>' if ratio < 0.9 else "about your average")
    # the gap to the clan just above (or below when first)
    ahead = [r for r in a["rivals"] if r["gap"] > 0]
    behind = [r for r in a["rivals"] if r["gap"] < 0]
    if ahead:
        r = min(ahead, key=lambda x: x["gap"])
        gap_v, gap_s = f'−{e(sh(r["gap"]))}', f'behind #{r["rank"]} {e(tags[r["id"]])}'
        t, cl = _trend(r)
        gap_s += f' · <span class="{"up" if cl == "good" else "dn" if cl == "bad" else ""}">{e(t)}</span>'
    elif behind:
        r = max(behind, key=lambda x: x["gap"])
        gap_v, gap_s = f'+{e(sh(-r["gap"]))}', f'ahead of #{r["rank"]} {e(tags[r["id"]])}'
        t, cl = _trend(r)
        gap_s += f' · <span class="{"up" if cl == "good" else "dn" if cl == "bad" else ""}">{e(t)}</span>'
    else:
        gap_v, gap_s = "–", ""
    tiles = (f'<div class="tile main"><div class="k">This hour</div><div class="v">+{e(sh(a["hour"]))}</div><div class="s">{hour_vs or "&nbsp;"}</div></div>'
             f'<div class="tile"><div class="k">Last {span_txt}</div><div class="v">+{e(sh(a["day"]))}</div><div class="s">avg +{e(sh(a["avg"]))} per hour</div></div>'
             f'<div class="tile"><div class="k">Place</div><div class="v">#{a["rank"]} {move}</div><div class="s">{("same place as " if not rm else "vs ") + (span_txt + " ago" if a["span_h"] >= 2 else "the last check")}</div></div>'
             f'<div class="tile"><div class="k">Gap</div><div class="v">{gap_v}</div><div class="s">{gap_s or "&nbsp;"}</div></div>')
    rows_in = sorted([{"id": me, "rank": a["rank"], "pts": a["pts"], "gap": 0, "hour": a["hour"], "day": a["day"], "d3": None, "me": True}]
                     + a["rivals"], key=lambda r: r["rank"])
    rows = ['<div class="cr hd2"><span>#</span><span></span><span>Clan</span><span class="r">Points</span><span class="r">Gap to you</span>'
            '<span class="r">Last hour</span><span class="r">Last ' + span_txt + '</span><span>Trend</span></div>']
    for r in rows_in:
        info = clans.get(r["id"]) or {}
        ic = icons.get(int(info["i"])) if info.get("i") else None
        img = f'<img src="{e(ic)}">' if ic else '<span></span>'
        if r.get("me"):
            gap, trend = "you", '<span class="chip2 flat">YOU</span>'
        else:
            gap = f'{"+" if r["gap"] > 0 else "−"}{sh(abs(r["gap"]))}'
            t, cl = _trend(r)
            trend = f'<span class="chip2 {cl}">{e(t)}</span>'
        hr = "–" if r["hour"] is None else f'+{sh(r["hour"])}'
        dy = "–" if r["day"] is None else f'+{sh(r["day"])}'
        rows.append(f'<div class="cr{" me" if r.get("me") else ""}"><span class="n">{r["rank"]}</span>{img}'
                    f'<span class="nm" style="color:{colors[r["id"]]}">{e(info.get("n") or "?")} <small style="color:#9aaba4;font-weight:600">[{e(info.get("g") or "?")}]</small></span>'
                    f'<span class="r">{e(sh(r["pts"]))}</span><span class="r">{e(gap)}</span><span class="r">{e(hr)}</span>'
                    f'<span class="r">{e(dy)}</span>{trend}</div>')
    img = f'<img src="{e(icons.get(int(c["icon"])))}">' if c.get("icon") and icons.get(int(c["icon"])) else ""
    stamp = f"{loc:%a %d %b} · {loc:%H:%M}" + (" UTC" if str(tz) == "UTC" else "")
    since = f"{_tl(a['first_t'], tz):%a %H:%M} to {loc:%a %H:%M}"
    return cc.page(f'''<div class="card wide">
 <div class="top"><div class="tag">{e(tag)} · TRENDS</div><div class="when">{e(stamp)}</div></div>
 <div class="hd"><div><h1>{e(c["name"].upper())} · LAST {e(span_txt.upper())}</h1><div class="sb">{e(since)} · against the clans next to you</div></div>
  <div class="cl"><div><div class="cn">{e(c["name"])}</div><div class="cp">{e(sh(a["pts"]))} pts</div></div>{img}</div></div>
 <div class="tiles">{tiles}</div>
 <div class="charts"><div class="panel"><h3>Points gained, you and the clans next to you</h3>{line_chart(a, colors, tags, tz)}</div>
  <div class="panel"><h3>Your points per hour</h3>{bar_chart(a, tz)}</div></div>
 <div class="close">{"".join(rows)}</div>
 <div class="foot"><span>{e(note) if note else "Graph shows points gained since " + e(f"{_tl(a['first_t'], tz):%H:%M}") + ", so steeper lines are climbing faster"}</span><span>PetUniverse Tracker</span></div>
</div>''', CSS)


async def make_png(gid, c, now=None, tag="⚔️ CLAN WAR"):
    """The trend picture for clan `c` (a clan dict from the site) as PNG bytes, or None when there is not enough
    history yet (fewer than two hourly rounds in this war) or the picture failed."""
    a = analyse(c["id"], now)
    if not a:
        return None
    ids = [int(c["icon"])] if c.get("icon") else []
    ids += [int(a["clans"][r["id"]]["i"]) for r in a["rivals"] if (a["clans"].get(r["id"]) or {}).get("i")]
    icons = await pu.asset_icons(ids)
    return await render.render(build_html(c, a, icons, db.tz(gid), tag), width=1240, card_width=1200)


def simulated_board(season, now=None):
    """A made-up 24 hours of history ending at the clans' real points now, only for the /war test example."""
    import random
    now = now or time.time()
    rnd = random.Random(int(now // 3600))
    ranked = sorted(season, key=lambda c: -float(c.get("points") or 0))
    pts = {c["id"]: float(c.get("points") or 0) for c in ranked}
    rate = {k: v / 168 for k, v in pts.items()}  # about a week of war
    es = []
    for h in range(25):
        es.append({"t": now - h * 3600, "c": {k: [0, v] for k, v in pts.items()}})
        for k in pts:
            pts[k] = max(0.0, pts[k] - rate[k] * rnd.uniform(0.45, 1.7))
    es.reverse()
    for x in es:
        for n, k in enumerate(sorted(x["c"], key=lambda k: -x["c"][k][1]), 1):
            x["c"][k][0] = n
    return {"war": "EXAMPLE", "e": es,
            "clans": {c["id"]: {"n": c.get("name"), "g": c.get("tag"), "i": c.get("icon")} for c in ranked}}


async def make_example(gid, c):
    """The trend picture with simulated history, for /war test when no war has history yet."""
    season = await pu.season_clans()
    board = simulated_board(season)
    a = analyse(c["id"], board["e"][-1]["t"], board)
    if not a:
        return None
    ids = [int(c["icon"])] if c.get("icon") else []
    ids += [int(board["clans"][r["id"]]["i"]) for r in a["rivals"] if board["clans"][r["id"]].get("i")]
    icons = await pu.asset_icons(ids)
    note = "EXAMPLE: the history in this picture is simulated. Real pictures use the war's real history."
    return await render.render(build_html(c, a, icons, db.tz(gid), "🧪 EXAMPLE", note), width=1240, card_width=1200)
