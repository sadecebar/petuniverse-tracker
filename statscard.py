"""The player stats picture for /stats player: same facts, labels and icons as the player page on
petsuniverse.org, split into pages (Overview, Rankings, Gameplay)."""
import html
import re
import time
from datetime import datetime, timezone

import statdata

ACCENT, GLOW = "#fbbf24", "rgba(168,85,247,.42)"
e = lambda x: html.escape(str(x)) if x not in (None, "") else ""

# ------------------------------------------------------------------ number formats (the site's)
_ES = ["", "k", "m", "b", "t", "Qd", "Qn", "sx", "Sp", "Oc", "No", "de"]
_VS = ["k", "m", "b", "t", "qd", "qn", "sx", "sp", "oc", "no", "dc", "ud", "dd", "td", "qad", "qid", "sxd", "spd",
       "ocd", "nod", "vg"]


def _n(v):
    try:
        v = float(v)
        return v if v == v and abs(v) != float("inf") else 0.0
    except (TypeError, ValueError):
        return 0.0


def _g(x):
    """JS-style number text: 21.0 -> '21', 124.5 -> '124.5'."""
    return str(int(x)) if x == int(x) else repr(x)


def _ls(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def f_big(v):
    v = int(max(0, _n(v)))
    for a in range(1, len(_ES) + 1):
        if v < 10 ** (a * 3):
            return _g(int(v / (10 ** ((a - 1) * 3) / 10)) / 10) + _ES[a - 1]
    return str(v)


def f_val(v):
    a = round(_n(v))
    if abs(a) < 1000:
        return str(a)
    for n, suf in enumerate(_VS):
        l = a / 10 ** (3 * (n + 1))
        r = float(f"{l:.{2 if abs(l) < 10 else 1 if abs(l) < 100 else 0}f}")
        if abs(r) < 1000 or n == len(_VS) - 1:
            return _g(r) + suf
    return str(a)


def f_mult(v):
    v = _n(v)
    return "x" + (re.sub(r"\B(?=(\d{3})+(?!\d))", " ", str(int(v + .5))) if v >= 1000 else _ls(v))


def f_dur(v):
    a = int(max(0, _n(v)))
    d, h, m = a // 86400, a % 86400 // 3600, a % 3600 // 60
    return f"{d}d {h}h {m}m" if d else f"{h}h {m}m" if h else f"{m}m"


def f_date(v):
    v = _n(v)
    return "-" if v <= 0 else datetime.fromtimestamp(v, timezone.utc).strftime("%d.%m.%Y")


FMT = {
    "big": f_big, "val": f_val, "mult": f_mult, "dur": f_dur, "date": f_date,
    "int": lambda v: f"{int(_n(v)):,}", "plain": lambda v: str(int(_n(v))),
    "mult3": lambda v: re.sub(r"(\.\d\d)0$", r"\1", f"x{_n(v):.3f}"),
    "plus": lambda v: f"+{_n(v) * 100:.1f}%", "pct100": lambda v: f"{_n(v) * 100:.1f}%",
    "pct": lambda v: _ls(_n(v)) + "%",
}


def rank_text(v):
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return "-"
    return f"#{int(v):,}" if v > 0 else "-" if v == 0 else "Hidden" if v == -1 else "Unranked" if v == -2 else f"#{int(-v):,}+"


def ago(t):
    s = max(0, int(time.time() - t))
    return "just now" if s < 60 else f"{s // 60} min ago" if s < 3600 else f"{s // 3600} h ago" if s < 86400 else f"{s // 86400} d ago"


# ------------------------------------------------------------------ pages
def _icon(i):
    return (f'<img class="ic" src="/assets/game/{i}.webp" onerror="this.style.visibility=&quot;hidden&quot;">'
            if i else '<span class="ic"></span>')


def _facts(rows):
    return "".join(f'<div class="fact">{_icon(i)}<span class="k">{e(k)}</span><span class="v">{e(v)}</span></div>'
                   for i, k, v in rows)


def _group(title, rows, cols=2):
    rows = [r for r in rows if r]
    if not rows:
        return ""
    return f'<h2>{e(title)}</h2><div class="facts c{cols}">{_facts(rows)}</div>'


def _rows(group_rows, st):
    return [(i, label, FMT[fmt](st[key])) for key, label, fmt, i in group_rows
            if isinstance(st.get(key), (int, float)) and not isinstance(st.get(key), bool)]


def pages(data):
    """The player JSON from the site -> [(title, html fragment)] of the pages worth showing."""
    p = data["player"]
    st = p.get("stats") or {}
    x = st.get("_x") if isinstance(st.get("_x"), dict) else {}
    groups = {g[0]: g[1] for g in statdata.GROUPS if g != "honey"}
    out = []

    # 1: overview, the biggest numbers first
    tiles = [("Total value", "TotalRAP"), ("Unique hatched", "UniqueHatched"), ("Eggs opened", "TotalEggs")]
    fmts = {k: (fmt, ic) for g in groups.values() for k, _l, fmt, ic in g}
    big = "".join(f'<div class="tile"><span class="k">{_icon(fmts[k][1])}{l}</span>'
                  f'<span class="v">{e(FMT[fmts[k][0]](st[k]))}</span></div>'
                  for l, k in tiles if isinstance(st.get(k), (int, float)))
    ov = (f'<div class="tiles">{big}</div>' if big else "") + \
        _group("Currencies", _rows([r for r in groups.get("Currencies", []) if r[0] != "TotalRAP"], st)) + \
        _group("Eggs", _rows([r for r in groups.get("Eggs", []) if r[0] != "TotalEggs"], st))
    out.append(("Overview", ov))

    # 2: rankings and masteries
    ranks = p.get("ranks") if isinstance(p.get("ranks"), dict) else {}
    rk = [(i, l, rank_text(ranks.get(f"{r}Info"))) for r, l, i in statdata.RANKS if isinstance(ranks.get(f"{r}Info"), (int, float))]
    rk = [r for r in rk if r[2] != "-"]
    ms = st.get("_ms") if isinstance(st.get("_ms"), dict) else {}
    bars = ""
    for name, ic in statdata.MASTERIES:
        if name in ms:
            lv = max(0, min(150, int(_n(ms[name]))))
            bars += (f'<div class="ms{" max" if lv >= 150 else ""}">{_icon(ic)}<div class="mb"><div class="mt"><b>{name}</b>'
                     f'<span>{"MAX" if lv >= 150 else f"Level {lv} / 150"}</span></div>'
                     f'<div class="bar"><i style="width:{lv / 1.5:.1f}%"></i></div></div></div>')
    rm = _group("Global rankings", rk) + (f'<h2>Masteries</h2><div class="mss">{bars}</div>' if bars else "")
    if rm:
        out.append(("Rankings", rm))

    # 3: the rest of the game
    gp = "".join(_group(t, _rows(groups.get(t, []), st)) for t in ("Breakables", "The Moon", "Fishing", "Other"))
    war = data.get("war")
    if isinstance(war, dict) and war.get("points") is not None:
        gp += _group("Clan war", [(None, "Clan points", f_big(war["points"])),
                                  (None, "Place in the war", f"#{war.get('place')}") if war.get("place") else None,
                                  (None, "Place in the clan", f"#{war.get('in_clan')}") if war.get("in_clan") else None])
    if gp:
        out.append(("Gameplay", gp))

    return out


# ------------------------------------------------------------------ html
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{background:transparent;font-family:'Outfit','Noto Sans','DejaVu Sans',sans-serif;color:#f4f4f7}
.card{width:600px;border-radius:30px;padding:24px 26px 20px;position:relative;overflow:hidden;
  background:radial-gradient(120% 55% at 50% 0%,var(--glow) 0%,rgba(0,0,0,0) 62%),linear-gradient(180deg,#17151f 0%,#0d0c12 100%);
  border:1.5px solid color-mix(in srgb,var(--accent) 45%,transparent)}
.card:before{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.5px);background-size:46px 46px;opacity:.09}
.card>*{position:relative}
.top{display:flex;justify-content:space-between;align-items:center}
.tag{font-size:13px;font-weight:800;letter-spacing:.18em;color:var(--accent);padding:7px 14px;border-radius:99px;
  background:color-mix(in srgb,var(--accent) 14%,transparent);border:1px solid color-mix(in srgb,var(--accent) 40%,transparent)}
.pg{font-size:14px;color:#a1a1b5;font-weight:600}
.who{display:flex;align-items:center;gap:16px;margin:18px 0 6px}
.av{width:76px;height:76px;border-radius:50%;background:#2a2838;object-fit:cover;flex:none;border:2px solid color-mix(in srgb,var(--accent) 55%,transparent)}
.who h1{font-size:32px;font-weight:800;line-height:1.05;letter-spacing:-.01em}
.who .u{font-size:15px;color:#9a9ab0;margin-top:2px}
.pills{display:flex;gap:8px;margin-top:8px;flex-wrap:wrap}
.pill{font-size:14px;font-weight:600;padding:4px 12px;border-radius:99px;background:#ffffff12;color:#d7d7e3;display:flex;align-items:center;gap:6px}
.pill.t{color:#111;background:var(--accent);font-weight:800}
.pill img{width:20px;height:20px;border-radius:5px;object-fit:cover}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:14px}
.tile{background:#ffffff0b;border:1px solid #ffffff12;border-radius:18px;padding:12px 14px;display:flex;flex-direction:column;gap:4px;min-width:0}
.tile:first-child{background:color-mix(in srgb,var(--accent) 13%,transparent);border-color:color-mix(in srgb,var(--accent) 38%,transparent)}
.tile .k{font-size:12px;color:#9a9ab0;font-weight:600;letter-spacing:.05em;text-transform:uppercase;display:flex;align-items:center;gap:6px;white-space:nowrap}
.tile .k .ic{width:18px;height:18px}
.tile .v{font-size:26px;font-weight:800;white-space:nowrap}
.tile:first-child .v{color:var(--accent)}
h2{font-size:14px;font-weight:800;letter-spacing:.14em;color:#b9a6e8;text-transform:uppercase;margin:18px 0 8px}
.facts{display:grid;gap:6px}.facts.c2{grid-template-columns:1fr 1fr}.facts.c1{grid-template-columns:1fr}
.fact{display:flex;align-items:center;gap:9px;background:#ffffff0a;border:1px solid #ffffff10;border-radius:14px;padding:7px 11px;min-width:0}
.ic{width:26px;height:26px;object-fit:contain;flex:none;display:inline-block}
.fact .k{font-size:14px;color:#c4c4d4;font-weight:600;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.fact .v{font-size:16px;font-weight:800;white-space:nowrap}
.mss{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.ms{display:flex;align-items:center;gap:9px;background:#ffffff0a;border:1px solid #ffffff10;border-radius:14px;padding:8px 11px}
.ms .mb{flex:1;min-width:0}.ms .mt{display:flex;justify-content:space-between;align-items:baseline;font-size:13px}
.ms .mt b{font-weight:800;font-size:14px}.ms .mt span{color:#9a9ab0;font-weight:600}
.ms.max .mt span{color:var(--accent);font-weight:800}
.bar{height:6px;border-radius:99px;background:#ffffff14;overflow:hidden;margin-top:5px}
.bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#a78bfa,var(--accent))}
.foot{display:flex;justify-content:space-between;margin-top:16px;font-size:13px;color:#7c7c92}
"""


def build(data, page, total, title, body, avatar=None, clan=None):
    """One page of the card as a full HTML document with a .card element."""
    p = data["player"]
    pills = ""
    if p.get("title"):
        pills += f'<span class="pill t">{e(p["title"])}</span>'
    if clan:
        icon = f'<img src="{e(clan["icon_url"])}">' if clan.get("icon_url") else ""
        pills += f'<span class="pill">{icon}{e(clan.get("name"))} <small>[{e(clan.get("tag"))}]</small></span>'
    elif p.get("clan"):
        pills += f'<span class="pill">{e(p["clan"])}</span>'
    av = f'<img class="av" src="{e(avatar)}">' if avatar else '<div class="av"></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="card" style="--accent:{ACCENT};--glow:{GLOW}">
  <div class="top"><div class="tag">PLAYER STATS</div><div class="pg">{e(title)} · {page}/{total}</div></div>
  <div class="who">{av}<div><h1>{e(p.get('display') or p.get('name'))}</h1><div class="u">@{e(p.get('name'))}</div>
    <div class="pills">{pills}</div></div></div>
  {body}
  <div class="foot"><span>Updated {e(ago(p.get('at') or time.time()))} · petsuniverse.org</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""
