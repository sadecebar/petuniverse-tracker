"""The /warhistory picture: one row per past war with the player's place and points."""
import time
from datetime import datetime, timezone

import statscard as sc

e = sc.e
CSS = sc.CSS + """
.card{width:760px}
.who{margin:18px 0 0}
.tiles{margin-top:16px}
.wars{display:flex;flex-direction:column;gap:8px;margin-top:18px}
.war{display:flex;align-items:center;gap:14px;background:#ffffff0a;border:1px solid #ffffff10;border-radius:18px;padding:12px 16px}
.war.top{background:color-mix(in srgb,var(--accent) 12%,transparent);border-color:color-mix(in srgb,var(--accent) 40%,transparent)}
.pl{width:78px;text-align:center;flex:none}
.pl b{display:block;font-size:30px;font-weight:800;line-height:1}
.war.top .pl b{color:var(--accent)}
.pl small{font-size:12px;color:#9a9ab0;font-weight:600;letter-spacing:.05em}
.wm{flex:1;min-width:0}
.wm .n{font-size:19px;font-weight:800}
.wm .d{font-size:13px;color:#9a9ab0;margin-top:1px}
.wm .c{font-size:14px;color:#c4c4d4;font-weight:600;margin-top:5px}
.pts{text-align:right;flex:none}
.pts b{display:block;font-size:24px;font-weight:800}
.pts small{font-size:12px;color:#9a9ab0;font-weight:600;letter-spacing:.05em}
.empty{color:#9a9ab0}
"""


def build(hit, rows, avatar=None):
    """hit: the site's player search hit; rows: war_results rows of the player, newest first."""
    best = min(rows, key=lambda r: r["war_place"])
    tiles = [("Wars saved", str(len(rows))), ("Best place", f"#{best['war_place']:,}"),
             ("Average place", f"#{round(sum(r['war_place'] for r in rows) / len(rows)):,}")]
    tiles_html = "".join(f'<div class="tile"><span class="k">{e(k)}</span><span class="v">{e(v)}</span></div>'
                         for k, v in tiles)
    war_html = ""
    for r in rows:
        date = datetime.fromtimestamp(r["war_end"], timezone.utc).strftime("%d %b %Y")
        top = r["war_place"] <= 10
        war_html += (
            f'<div class="war{" top" if top else ""}"><div class="pl"><b>#{r["war_place"]:,}</b><small>OF {r["players"]:,}</small></div>'
            f'<div class="wm"><div class="n">{e(r["war_name"])}</div><div class="d">Ended {date}</div>'
            f'<div class="c">#{r["clan_place"]} of {r["clan_size"]} in {e(r["clan_name"])} [{e(r["clan_tag"])}]'
            f' · clan finished #{r["clan_rank"]}</div></div>'
            f'<div class="pts"><b>{e(sc.f_big(r["points"]))}</b><small>WAR POINTS</small></div></div>')
    clan = hit.get("clan") if isinstance(hit.get("clan"), dict) else None
    pills = f'<span class="pill">{e(clan.get("name"))} <small>[{e(clan.get("tag"))}]</small></span>' if clan else ""
    av = f'<img class="av" src="{e(avatar)}">' if avatar else '<div class="av"></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body><div class="card" style="--accent:{sc.ACCENT};--glow:{sc.GLOW}">
  <div class="top"><div class="tag">WAR HISTORY</div></div>
  <div class="who">{av}<div><h1>{e(hit.get('display') or hit.get('name'))}</h1><div class="u">@{e(hit.get('name'))}</div>
    <div class="pills">{pills}</div></div></div>
  <div class="tiles">{tiles_html}</div>
  <div class="wars">{war_html}</div>
  <div class="foot"><span>Saved when each war ended · top 50 clans</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""
