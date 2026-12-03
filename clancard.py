"""Card style shared by the clan war and rubies pictures (the clan tracker's look, blue)."""
import html
import math

e = lambda x: html.escape(str(x)) if x not in (None, "") else ""
MEDAL = {1: ("#ffd34d", "#7a5a00"), 2: ("#e5e9ef", "#4b5563"), 3: ("#f0a56b", "#6b3410")}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{margin:0;background:transparent;font-family:'Outfit','Noto Sans','DejaVu Sans',sans-serif;color:#f4f4f7}
.card{width:600px;border-radius:30px;padding:26px 24px 20px;position:relative;overflow:hidden;
 background:radial-gradient(120% 60% at 50% 0%,rgba(56,189,248,.28) 0%,rgba(0,0,0,0) 60%),linear-gradient(180deg,#0f191d 0%,#0d1012 100%);
 border:1.5px solid rgba(56,189,248,.4)}
.card:before{content:"";position:absolute;inset:0;pointer-events:none;background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.5px);background-size:46px 46px;opacity:.08}
.top{display:flex;justify-content:space-between;align-items:center;position:relative}
.tag{font-size:13px;font-weight:800;letter-spacing:.18em;color:#38bdf8;padding:7px 14px;border-radius:99px;background:rgba(56,189,248,.12);border:1px solid rgba(56,189,248,.4)}
.when{font-size:14px;color:#a1b5ac;font-weight:600}
.av{border-radius:50%;background:#26302c;object-fit:cover;display:flex;align-items:center;justify-content:center;font-weight:800;color:#9fc7b6;flex:none}
.foot{display:flex;justify-content:space-between;margin-top:14px;font-size:12px;color:#6b7d75;position:relative}
/* board */
h1{font-size:34px;font-weight:800;margin:18px 0 4px;position:relative}
.meta{display:flex;gap:8px;margin-bottom:16px;position:relative}
.chip{font-size:14px;font-weight:600;padding:5px 12px;border-radius:99px;background:#ffffff10;color:#cfe3da}
.chip.end{color:#111;background:#38bdf8;font-weight:800}
.row{display:flex;align-items:center;gap:12px;padding:12px 14px;margin-top:8px;border-radius:18px;background:#ffffff0a;border:1px solid #ffffff12;position:relative}
.row.first{background:rgba(255,211,77,.09);border-color:rgba(255,211,77,.35)}
.row.me{background:rgba(56,189,248,.12);border:1.5px solid rgba(56,189,248,.6)}
.rk{width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px;flex:none}
.mid{flex:1;min-width:0}
.nm{font-size:18px;font-weight:800;display:flex;align-items:center;gap:7px;white-space:nowrap}
.you{font-size:11px;font-weight:800;letter-spacing:.12em;color:#111;background:#38bdf8;padding:2px 7px;border-radius:6px}
.mv{font-size:12px;font-weight:800}.mv.up{color:#38bdf8}.mv.dn{color:#f87171}
.sub{font-size:13px;color:#9aaba4;margin-top:1px;display:flex;align-items:center;gap:6px}
.tg{font-size:12px;font-weight:600;border:1px solid;border-radius:99px;padding:1px 7px}
.spd{display:flex;align-items:center;gap:8px;margin-top:6px}
.bar{flex:1;height:6px;border-radius:99px;background:#ffffff12;overflow:hidden}
.bar i{display:block;height:100%;border-radius:99px;background:linear-gradient(90deg,#38bdf8,#a7f3d0)}
.sp{font-size:12px;color:#cfe3da;font-weight:600;white-space:nowrap}.sp.none{color:#6b7d75}
.val{text-align:right;font-size:24px;font-weight:800;white-space:nowrap}
.val small{font-size:12px;color:#9aaba4;margin-left:3px}
.gap{text-align:center;color:#6b7d75;font-size:13px;margin:10px 0 2px;letter-spacing:.1em;position:relative}
/* analysis */
h2{font-size:15px;font-weight:800;letter-spacing:.12em;color:#9fc7b6;text-transform:uppercase;margin:20px 0 8px;position:relative}
.box{background:#ffffff0a;border:1px solid #ffffff12;border-radius:18px;padding:6px 14px;position:relative}
.ln{display:flex;align-items:center;gap:10px;padding:8px 0;border-top:1px solid #ffffff0d}.ln:first-child{border-top:0}
.ln .t{flex:1;min-width:0;font-size:15px}.ln .t b{font-weight:800}.ln .t small{display:block;color:#9aaba4;font-size:12px}
.ln .r{font-size:13px;color:#cfe3da;font-weight:600;white-space:nowrap;text-align:right}
.em{font-size:20px;width:26px;text-align:center;flex:none}
.ov{display:flex;align-items:center;gap:8px}.ov .ar{color:#38bdf8;font-weight:800;font-size:18px}
.eta{font-size:20px;font-weight:800;color:#38bdf8}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;position:relative}
.pr{display:flex;align-items:center;gap:8px;background:#ffffff0a;border:1px solid #ffffff12;border-radius:14px;padding:6px 10px;font-size:14px;font-weight:600;min-width:0}
.pr .n{font-weight:800;width:24px;color:#9fc7b6}.pr .nm2{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pr.me{border-color:rgba(56,189,248,.7);background:rgba(56,189,248,.12)}
.up{color:#38bdf8;font-weight:800;font-size:12px}.dn{color:#f87171;font-weight:800;font-size:12px}.eq{color:#6b7d75;font-size:12px}
.ok{color:#38bdf8;font-weight:800}.no{color:#f87171;font-weight:800}
.note{color:#9aaba4;font-size:13px;margin-top:8px;position:relative}
/* members (wide card) */
.card.wide{width:1200px}
.cols{display:grid;grid-template-columns:1fr 1fr;grid-auto-flow:column;column-gap:18px;position:relative}
.hd{display:flex;justify-content:space-between;align-items:center;margin:16px 0 8px;position:relative}
.hd h1{margin:0 0 4px}.hd .sb{font-size:15px;color:#a1b5ac;font-weight:600}
.cl{display:flex;align-items:center;gap:12px;text-align:right}.cl .cn{font-size:26px;font-weight:800}
.cl .cp{font-size:15px;color:#a1b5ac;font-weight:600;display:flex;align-items:center;gap:8px;justify-content:flex-end}
.cl img{width:56px;height:56px;border-radius:14px;object-fit:cover}
.gn{font-size:15px;font-weight:800;color:#4ade80;background:rgba(74,222,128,.14);border:1px solid rgba(74,222,128,.5);padding:5px 13px;border-radius:99px;white-space:nowrap}
.gn.z{color:#9a9ab0;background:#ffffff10;border-color:#ffffff22}
.vr{display:flex;align-items:center;gap:12px}
"""
CSS += """
.pl{font-size:15px;font-weight:800;color:#111;background:#38bdf8;padding:5px 12px;border-radius:99px;white-space:nowrap}
.mvu{color:#4ade80;font-weight:800;font-size:14px}.mvd{color:#f87171;font-weight:800;font-size:14px}
"""


def page(body, css_extra=""):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{css_extra}</style></head><body>{body}</body></html>'


SUFFIX = ["", "K", "M", "B", "T", "Qa", "Qi", "Sx", "Sp", "Oc", "No", "Dc", "UDc", "DDc"]


def sh(v, signed=False):
    """107.92e24 -> '107.92Sp' (K, M, B, T, Qa, Qi, Sx, Sp, Oc, No, Dc ...)."""
    sign = ("-" if v < 0 else "+") if signed else ("-" if v < 0 else "")
    av = abs(v)
    if av < 999.995:
        return f"{sign}{int(av)}" if float(av).is_integer() else f"{sign}{av:.2f}"
    ex = int(math.floor(math.log10(av))) // 3
    mant = av / 10 ** (3 * ex)
    if round(mant, 2) >= 1000:
        ex, mant = ex + 1, mant / 1000
    if ex >= len(SUFFIX):
        return f"{sign}{av:.2e}".replace("e+", "e")
    return f"{sign}{mant:.2f}{SUFFIX[ex]}"
