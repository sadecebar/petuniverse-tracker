"""The hatch picture card (same look as the old hatch tracker's card)."""
import html
import re

THEMES = {  # rarity -> (accent, glow)
    "secret": ("#c084fc", "rgba(168,85,247,.55)"),
    "exclusive": ("#facc15", "rgba(250,204,21,.45)"),
    "mythical": ("#f87171", "rgba(239,68,68,.5)"),
    "legendary": ("#fb923c", "rgba(249,115,22,.5)"),
}
DEFAULT_THEME = ("#60a5fa", "rgba(59,130,246,.45)")


def short(v):
    """2181 -> '2,181'; 163.3 -> '163'; 2334.6 -> '2.33K'; 133386693 -> '133.4M'."""
    if v is None:
        return None
    v = float(v)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if v >= div * (10 if suf == "K" else 1):
            x = v / div
            t = f"{x:.2f}" if x < 10 else f"{x:.1f}" if x < 100 else f"{x:.0f}"
            return (t.rstrip("0").rstrip(".") if "." in t else t) + suf  # never turn 400 into 4
    return f"{v:,.0f}"


def chance_text(pct):
    """API chance is a PERCENT (like the site's popup: 1/round(100/chance)). 2.5e-7 -> '1 in 400M'."""
    if not pct or pct <= 0:
        return None
    return "1 in 1" if pct >= 100 else f"1 in {short(round(100 / pct))}"


def luck_text(x):
    """Same as the popup: 14.175 -> '14.18x', 150 -> '150x'."""
    if not x:
        return None
    return f"{x:.0f}x" if x >= 100 else f"{round(x, 2):g}x"


def odds_text(catalog):
    """Catalogue odds only when they really are odds ('1 in 7,500'); anything else ('Honey Island',
    'Clan War #1', '1 in ???') means unknown."""
    m = re.fullmatch(r"1 in ([\d,]+)", (catalog or "").strip())
    return f"1 in {short(m.group(1).replace(',', ''))}" if m else None


# Mutations, same table and icons as the site (/assets/game/ui/mut_<key>.webp).
MUTS = {"UpsideDown": "Upside Down", "Taco": "Taco", "Wet": "Wet", "UFO": "UFO", "Hacker": "Hacker",
        "Rainbow": "Rainbow", "Evil": "Evil", "Shadow": "Shadow", "TrickOrTreat": "Trick or Treat", "BIG": "BIG"}


def pet_muts(pet):
    pet = str(pet or "")
    return [m for m in pet.split("|", 1)[1].split("+") if m in MUTS] if "|" in pet else []


def mut_badges(pet):
    """'Turkey Titan|Taco+BIG' -> the site's mutation icons, stacked on the pet like in game."""
    pet = str(pet or "")
    keys = [m for m in pet.split("|", 1)[1].split("+") if m in MUTS] if "|" in pet else []
    if not keys:
        return ""
    return '<div class="muts">' + "".join(f'<img src="/assets/game/ui/mut_{m}.webp" title="{MUTS[m]}">' for m in keys) + "</div>"


# Golden and Diamond pets get a gold or diamond card.
TIER_THEME = {"Golden": ("#fbbf24", "rgba(245,158,11,.55)"), "Diamond": ("#67e8f9", "rgba(34,211,238,.5)")}
TIER_CSS = """
.card.tier-golden{border:2px solid rgba(251,191,36,.8);background:
  linear-gradient(115deg,rgba(0,0,0,0) 22%,rgba(255,226,140,.10) 38%,rgba(0,0,0,0) 52%,rgba(255,226,140,.06) 64%,rgba(0,0,0,0) 74%),
  radial-gradient(120% 70% at 50% 0%,rgba(251,191,36,.45) 0%,rgba(0,0,0,0) 60%),
  linear-gradient(160deg,#2c2008 0%,#130e05 55%,#1f1607 100%)}
.card.tier-diamond{border:2px solid rgba(103,232,249,.8);background:
  linear-gradient(115deg,rgba(0,0,0,0) 22%,rgba(210,250,255,.10) 38%,rgba(0,0,0,0) 52%,rgba(210,250,255,.06) 64%,rgba(0,0,0,0) 74%),
  radial-gradient(120% 70% at 50% 0%,rgba(103,232,249,.42) 0%,rgba(0,0,0,0) 60%),
  linear-gradient(160deg,#08242e 0%,#061016 55%,#0a1f29 100%)}
"""


def tier_of(pet=None, name=None):
    """'Golden Turkey Titan|Taco' -> 'Golden'. Without the key, read it off the shown name."""
    base = str(pet).split("|")[0] if pet else str(name or "")
    if not pet:
        while True:
            m = next((n for n in MUTS.values() if base.startswith(n + " ")), None)
            if not m:
                break
            base = base[len(m) + 1:]
    return next((t for t in TIER_THEME if base.startswith(t + " ")), None)


# How the site draws mutated pets: colour layers masked to the pet's shape, Upside Down flipped.
FX = {"Rainbow": "fx-rainbow", "Evil": "fx-evil", "Shadow": "fx-shadow", "TrickOrTreat": "fx-candy"}
FX_ALPHA = {"fx-shadow": {88364367261026: ".45", 112106132131377: ".45", 119502896335623: ".45",
                          79630354046970: ".45", 125813682575038: ".45"},
            "fx-rainbow": {78471204659276: ".85"}}  # per-picture strength, same as the site
FX_CSS = """
.pw{position:relative;display:inline-flex;line-height:0}
.pw.flip{rotate:180deg}
.fx{position:absolute;inset:0;mix-blend-mode:multiply;pointer-events:none;opacity:var(--a);
  -webkit-mask-size:contain;mask-size:contain;-webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;
  -webkit-mask-position:center;mask-position:center}
.fx-rainbow{--a:.65;background:repeating-linear-gradient(125deg,red 0,#ff8000,#ff0,#80ff00,#0f0,#00ff80,#0ff,#0080ff,#00f,#7f00ff,#f0f,#ff0080,red 85%)}
.fx-candy{--a:.5;background:repeating-linear-gradient(125deg,#ffe161 0,#ffd661,#ffb661,#ff8c61,#ff6161,#ff6180,#ff618c,#ff6180,#ff6161,#ff8c61,#ffb661,#ffd661,#ffe161 85%)}
.fx-shadow{--a:.78;background:#100a1a}
.fx-evil{--a:.22;background:red}
"""
_FX_JS = ("<script>(()=>{const w=document.currentScript.parentNode,i=w.querySelector('img');if(!i)return;"
          "const s=()=>w.querySelectorAll('.fx').forEach(f=>{f.style.webkitMaskImage=f.style.maskImage="
          "'url(\"'+(i.currentSrc||i.src)+'\")'});i.addEventListener('load',s);if(i.complete&&i.naturalWidth)s()})()</script>")


def mutate(pet_html, keys, icon=None):
    """Draw the pet the way the site does for its mutations (Rainbow, Shadow, Evil, Trick or Treat
    colours; Upside Down flipped). Other mutations only get their icon."""
    keys = list(keys or [])
    fx = [FX[k] for k in keys if k in FX]
    if not fx and "UpsideDown" not in keys:
        return pet_html
    try:
        icon = int(icon)
    except (TypeError, ValueError):
        icon = None
    layers = "".join(f'<span class="fx {f}"' + (f' style="--a:{FX_ALPHA[f][icon]}"' if icon in FX_ALPHA.get(f, {}) else "")
                     + '></span>' for f in fx)
    return f'<span class="pw{" flip" if "UpsideDown" in keys else ""}">{pet_html}{layers}{_FX_JS}</span>'


# The mutation icons raining down the card background, faint (BIG left out: it's the pet's size).
MUT_BG_CSS = """
.mbg{position:absolute;inset:0;pointer-events:none;overflow:hidden;
  -webkit-mask-image:linear-gradient(#000 0%,rgba(0,0,0,.25) 100%);mask-image:linear-gradient(#000 0%,rgba(0,0,0,.25) 100%)}
.drop{position:absolute;width:var(--s);height:var(--s);rotate:var(--r);opacity:var(--o)}
.drop img{width:100%;height:100%;object-fit:contain}
.drop:before{content:"";position:absolute;left:50%;bottom:78%;width:2px;height:calc(var(--s) * 1.5);translate:-50% 0;
  border-radius:2px;background:linear-gradient(rgba(255,255,255,0),rgba(255,255,255,.55))}
.card>*:not(.mbg){position:relative}
"""


def mut_bg(keys):
    import random
    keys = [k for k in keys or [] if k in MUTS and k != "BIG"]
    if not keys:
        return ""
    rnd = random.Random("+".join(keys))  # same pattern every time for the same mutations
    cols, rows, drops = 9, 5, []
    for row in range(rows):
        for col in range(cols):
            if rnd.random() < .3:
                continue
            k = keys[(row * cols + col) % len(keys)]
            left = (col + rnd.uniform(.05, .85)) / cols * 100
            top = (row + rnd.uniform(-.2, .6)) / rows * 100
            size = rnd.randint(30, 54)
            drops.append(f'<span class="drop" style="left:{left:.1f}%;top:{top:.1f}%;--s:{size}px;'
                         f'--r:{rnd.uniform(4, 18):.0f}deg;--o:{rnd.uniform(.13, .24):.2f}">'
                         f'<img src="/assets/game/ui/mut_{k}.webp"></span>')
    return f'<div class="mbg">{"".join(drops)}</div>'


# ------------------------------------------------------------------ html
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{background:transparent;font-family:'Outfit','Noto Sans','DejaVu Sans',sans-serif;color:#f4f4f7}
.card{width:600px;border-radius:30px;padding:26px 26px 22px;position:relative;overflow:hidden;
  background:radial-gradient(120% 70% at 50% 0%,var(--glow) 0%,rgba(0,0,0,0) 60%),
             linear-gradient(180deg,#17151f 0%,#0d0c12 100%);
  border:1.5px solid color-mix(in srgb,var(--accent) 45%,transparent)}
.card:before{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.5px);
  background-size:46px 46px;opacity:.10}
.top{display:flex;justify-content:space-between;align-items:center;position:relative}
.tag{font-size:13px;font-weight:800;letter-spacing:.18em;color:var(--accent);
  padding:7px 14px;border-radius:99px;background:color-mix(in srgb,var(--accent) 14%,transparent);
  border:1px solid color-mix(in srgb,var(--accent) 40%,transparent)}
.when{font-size:14px;color:#a1a1b5;font-weight:600}
.hero{height:300px;display:flex;align-items:center;justify-content:center;position:relative;margin:6px 0 2px}
.halo{position:absolute;width:290px;height:290px;border-radius:50%;
  background:radial-gradient(circle,var(--glow) 0%,rgba(0,0,0,0) 68%)}
.ring{position:absolute;width:250px;height:250px;border-radius:50%;
  border:2px dashed color-mix(in srgb,var(--accent) 35%,transparent)}
.pet{position:relative;max-width:270px;max-height:270px;width:270px;object-fit:contain;
  filter:drop-shadow(0 18px 26px rgba(0,0,0,.6))}
.nopet{position:relative;font-size:150px}
.spark{position:absolute;color:var(--accent);opacity:.9}
h1{font-size:40px;font-weight:800;text-align:center;line-height:1.05;letter-spacing:-.01em;position:relative}
.sub{display:flex;justify-content:center;gap:10px;margin:12px 0 20px;position:relative}
.chip{font-size:16px;font-weight:600;padding:6px 14px;border-radius:99px;background:#ffffff10;color:#d7d7e3}
.chip.r{color:#111;background:var(--accent);font-weight:800}
.muts{position:absolute;top:18px;right:calc(50% - 158px);display:flex;flex-direction:column;gap:6px;z-index:2}
.muts img{width:64px;height:64px;object-fit:contain;filter:drop-shadow(0 4px 8px rgba(0,0,0,.65))}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;position:relative}
.tile{background:#ffffff0b;border:1px solid #ffffff12;border-radius:18px;padding:13px 16px}
.tile .k{font-size:13px;color:#9a9ab0;font-weight:600;letter-spacing:.06em;text-transform:uppercase}
.tile .v{font-size:25px;font-weight:800;margin-top:3px;white-space:nowrap}
.tile.main{background:color-mix(in srgb,var(--accent) 13%,transparent);
  border-color:color-mix(in srgb,var(--accent) 38%,transparent)}
.tile.main .v{color:var(--accent)}
.who{display:flex;align-items:center;gap:14px;margin-top:14px;padding:12px 16px;border-radius:18px;
  background:#ffffff0b;border:1px solid #ffffff12;position:relative}
.av{width:52px;height:52px;border-radius:50%;background:#2a2838;object-fit:cover;flex:none}
.who .n{font-size:20px;font-weight:800}
.who .u{font-size:14px;color:#9a9ab0}
.who .egg{margin-left:auto;text-align:right}
.who .egg .k{font-size:12px;color:#9a9ab0;letter-spacing:.06em;text-transform:uppercase;font-weight:600}
.who .egg .v{font-size:18px;font-weight:800}
.foot{display:flex;justify-content:space-between;margin-top:14px;font-size:13px;color:#7c7c92;position:relative}
"""


def build_html(c):
    """c: dict with name, serial, rarity, when, value, exists, odds, luck, display, username,
    avatar, egg, eggs_opened, pet_src."""
    accent, glow = THEMES.get((c.get("rarity") or "").lower(), DEFAULT_THEME)
    tier = tier_of(c.get("pet"), c.get("name"))
    if tier:
        accent, glow = TIER_THEME[tier]
    tcls = f" tier-{tier.lower()}" if tier else ""
    e = lambda x: html.escape(str(x)) if x not in (None, "") else ""
    tiles = [("\U0001F3AB Value", c.get("value"), True), ("\U0001F30D Exists", c.get("exists"), False),
             ("\U0001F3B2 Base chance", c.get("odds") or "???", False),
             ("\U0001F3AF Your chance", c.get("pchance"), False),
             ("\U0001F340 Luck", c.get("luck"), False), ("✨ Secret luck", c.get("sluck"), False)]
    tiles = [t for t in tiles if t[1]]
    eggs_tile = len(tiles) % 2 == 1  # keep the grid even
    if eggs_tile:
        tiles.append(("\U0001F95A Eggs opened", c.get("eggs_opened") or "-", False))
    grid = "".join(f'<div class="tile{" main" if m else ""}"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>'
                   for k, v, m in tiles)
    if c.get("pet_src"):
        pet = f'<img class="pet" src="{c["pet_src"]}">'
    elif c.get("pet_icon"):  # icon id from the hatch API, loaded like the site does
        pet = pet_img(c["pet_icon"], "pet")
    else:
        pet = '<div class="nopet">\U0001F95A</div>'
    av = f'<img class="av" src="{e(c["avatar"])}">' if c.get("avatar") else '<div class="av"></div>'
    sparks = "".join(f'<div class="spark" style="left:{x}px;top:{y}px;font-size:{s}px">✦</div>'
                     for x, y, s in ((110, 40, 30), (440, 70, 22), (470, 210, 16), (95, 220, 18)))
    user = f"@{e(c['username'])}" if c.get("username") else ""
    foot_l = f"\U0001F95A {e(c['eggs_opened'])} eggs opened" if c.get("eggs_opened") and not eggs_tile else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{FX_CSS}{MUT_BG_CSS}{TIER_CSS}</style></head>
<body><div class="card{tcls}" style="--accent:{accent};--glow:{glow}">{mut_bg(pet_muts(c.get("pet")))}
  <div class="top"><div class="tag">{e(c.get('tag') or 'NEW HATCH')}</div><div class="when">{e(c.get('when'))}</div></div>
  <div class="hero"><div class="halo"></div><div class="ring"></div>{sparks}{mutate(pet, pet_muts(c.get("pet")), c.get("pet_icon"))}{mut_badges(c.get("pet"))}</div>
  <h1>{e(c.get('name'))}</h1>
  <div class="sub">{f'<span class="chip r">{e(c["rarity"])}</span>' if c.get("rarity") else ""}
    {f'<span class="chip">#{e(c.get("serial"))}</span>' if c.get("serial") not in (None, "", 0) else ""}</div>
  <div class="grid">{grid}</div>
  <div class="who">{av}<div><div class="n">{e(c.get('display') or c.get('username') or '?')}</div>
    <div class="u">{user}</div></div>
    <div class="egg"><div class="k">Hatched from</div><div class="v">{e(c.get('egg'))}</div></div></div>
  <div class="foot"><span>{foot_l}</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""


def pet_img(icon, cls="pi"):
    """<img> for a pet icon id, loaded the way the site does it: the public asset first,
    then the protected /img.php link (works because cards are drawn on the site's own origin)."""
    if not icon:
        return f'<span class="{cls} none">\U0001F95A</span>'
    return (f'<img class="{cls}" src="/assets/game/s/{icon}.webp" '
            f'onerror="if(!this.dataset.t){{this.dataset.t=1;this.src=\'/img.php?a={icon}\'}}else{{this.remove()}}">')


LAND_CSS = """
.card.land{width:1000px;padding:26px 28px 20px}
.land .body{display:flex;gap:26px;align-items:center;margin-top:8px;position:relative}
.land .left{width:400px;flex:none}
.land .right{flex:1;min-width:0}
.land .hero{height:290px;margin:0}
.land h1{font-size:42px}
.land .sub{margin:12px 0 4px;flex-wrap:wrap}
.land .tile{padding:14px 18px}
.land .tile .k{font-size:14px}
.land .tile .v{font-size:30px}
.land .who{margin-top:12px}
.land .who .n{font-size:22px}
.land .who .egg .v{font-size:20px}
"""


def build_land(c):
    """Landscape card (pet left, numbers right): Discord shows wide pictures much bigger."""
    accent, glow = THEMES.get((c.get("rarity") or "").lower(), DEFAULT_THEME)
    tier = tier_of(c.get("pet"), c.get("name"))
    if tier:
        accent, glow = TIER_THEME[tier]
    tcls = f" tier-{tier.lower()}" if tier else ""
    e = lambda x: html.escape(str(x)) if x not in (None, "") else ""
    tiles = [("🎫 Value", c.get("value"), True), ("🌍 Exists", c.get("exists"), False),
             ("🎲 Base chance", c.get("odds") or "???", False),
             ("🎯 Your chance", c.get("pchance"), False),
             ("🍀 Luck", c.get("luck"), False), ("✨ Secret luck", c.get("sluck"), False)]
    tiles = [t for t in tiles if t[1]]
    eggs_tile = len(tiles) % 2 == 1
    if eggs_tile:
        tiles.append(("🥚 Eggs opened", c.get("eggs_opened") or "-", False))
    grid = "".join(f'<div class="tile{" main" if m else ""}"><div class="k">{e(k)}</div><div class="v">{e(v)}</div></div>'
                   for k, v, m in tiles)
    pet = pet_img(c["pet_icon"], "pet") if c.get("pet_icon") else '<div class="nopet">🥚</div>'
    av = f'<img class="av" src="{e(c["avatar"])}">' if c.get("avatar") else '<div class="av"></div>'
    sparks = "".join(f'<div class="spark" style="left:{x}px;top:{y}px;font-size:{s}px">✦</div>'
                     for x, y, s in ((40, 30, 30), (330, 40, 22), (350, 210, 16), (30, 220, 18)))
    user = f"@{e(c['username'])}" if c.get("username") else ""
    eggs = f"🥚 {e(c['eggs_opened'])} eggs opened" if c.get("eggs_opened") and not eggs_tile else ""
    serial = f'<span class="chip">#{e(c.get("serial"))}</span>' if c.get("serial") not in (None, "", 0) else ""
    rarity = f'<span class="chip r">{e(c["rarity"])}</span>' if c.get("rarity") else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}{LAND_CSS}{FX_CSS}{MUT_BG_CSS}{TIER_CSS}</style></head>
<body><div class="card land{tcls}" style="--accent:{accent};--glow:{glow}">{mut_bg(pet_muts(c.get("pet")))}
  <div class="top"><div class="tag">{e(c.get('tag') or 'NEW HATCH')}</div><div class="when">{e(c.get('when'))}</div></div>
  <div class="body">
    <div class="left"><div class="hero"><div class="halo"></div><div class="ring"></div>{sparks}{mutate(pet, pet_muts(c.get("pet")), c.get("pet_icon"))}{mut_badges(c.get("pet"))}</div>
      <h1>{e(c.get('name'))}</h1><div class="sub">{rarity}{serial}</div></div>
    <div class="right"><div class="grid">{grid}</div>
      <div class="who">{av}<div><div class="n">{e(c.get('display') or c.get('username') or '?')}</div>
        <div class="u">{user}</div></div>
        <div class="egg"><div class="k">Hatched from</div><div class="v">{e(c.get('egg'))}</div></div></div></div>
  </div>
  <div class="foot"><span>{eggs}</span><span>PetUniverse Tracker</span></div>
</div></body></html>"""
