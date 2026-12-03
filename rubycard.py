"""Rubies picture style (the rubies tracker's look)."""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{margin:0;background:transparent;font-family:'Outfit','Noto Sans','DejaVu Sans',sans-serif;color:#f4f4f7}
.card{width:600px;border-radius:30px;padding:26px 24px 20px;position:relative;overflow:hidden;
 background:radial-gradient(120% 60% at 50% 0%,rgba(244,63,94,.32) 0%,rgba(0,0,0,0) 60%),linear-gradient(180deg,#1a1216 0%,#0d0a0c 100%);
 border:1.5px solid rgba(244,63,94,.45)}
.card:before{content:"";position:absolute;inset:0;pointer-events:none;background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.5px);background-size:46px 46px;opacity:.08}
.top{display:flex;justify-content:space-between;align-items:center;position:relative}
.tag{font-size:13px;font-weight:800;letter-spacing:.18em;color:#fb7185;padding:7px 14px;border-radius:99px;background:rgba(244,63,94,.12);border:1px solid rgba(244,63,94,.45)}
.when{font-size:14px;color:#b5a1a8;font-weight:600}
.hero{display:flex;align-items:center;gap:18px;margin:22px 0 18px;position:relative}
.av{width:96px;height:96px;border-radius:50%;object-fit:cover;background:#2a2024;flex:none;
 box-shadow:0 0 0 3px rgba(244,63,94,.6),0 10px 30px rgba(0,0,0,.5)}
.who{flex:1;min-width:0}
.nm{font-size:26px;font-weight:800}
.tot{font-size:40px;font-weight:800;color:#fb7185;line-height:1.1}
.tot small{font-size:16px;color:#b5a1a8;font-weight:600;margin-left:6px}
.rk{text-align:center;flex:none}
.rk .n{font-size:46px;font-weight:800;line-height:1}
.rk .l{font-size:12px;color:#b5a1a8;letter-spacing:.12em;font-weight:700}
.rk .mv{font-size:14px;font-weight:800;margin-top:4px}
.up{color:#3ddc97}.dn{color:#f87171}.eq{color:#8a7a80}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;position:relative}
.tile{background:#ffffff0b;border:1px solid #ffffff12;border-radius:18px;padding:13px 16px}
.tile.main{background:rgba(244,63,94,.12);border-color:rgba(244,63,94,.4)}
.tile .k{font-size:12px;color:#a8969c;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.tile .v{font-size:26px;font-weight:800;margin-top:3px;white-space:nowrap}
.tile.main .v{color:#fb7185}
.tile .s{font-size:12px;color:#8a7a80;margin-top:1px}
h2{font-size:13px;font-weight:800;letter-spacing:.14em;color:#c9a7b1;text-transform:uppercase;margin:18px 0 8px;position:relative}
.chart{display:flex;align-items:flex-end;gap:6px;height:90px;padding:10px 12px 0;background:#ffffff0a;border:1px solid #ffffff12;border-radius:18px;position:relative}
.col{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%}
.col i{display:block;width:100%;border-radius:6px 6px 2px 2px;background:linear-gradient(180deg,#fb7185,#be123c);min-height:3px}
.col span{font-size:10px;color:#8a7a80;margin:4px 0 6px}
.nbs{background:#ffffff0a;border:1px solid #ffffff12;border-radius:18px;padding:4px 14px;position:relative}
.nb{display:flex;align-items:center;gap:10px;padding:9px 0;border-top:1px solid #ffffff0d}.nb:first-child{border-top:0}
.nb img,.nb .ph{width:36px;height:36px;border-radius:50%;object-fit:cover;background:#2a2024;flex:none}
.nb .t{flex:1;min-width:0;font-size:15px}.nb .t b{font-weight:800}.nb .t small{display:block;font-size:12px;color:#a8969c}
.nb .r{text-align:right;font-size:14px;font-weight:700;white-space:nowrap}
.note{color:#a8969c;font-size:13px;margin-top:10px;position:relative}
.foot{display:flex;justify-content:space-between;margin-top:14px;font-size:12px;color:#7a6a70;position:relative}
"""



ACC_CSS = """
.card.wide{width:820px}
.sum{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:20px 0 14px;position:relative}
.sum .tile.main .v{font-size:24px}
.hd,.ar{display:grid;grid-template-columns:44px 1fr 112px 104px 104px 112px;gap:12px;align-items:center;position:relative}
.hd{padding:0 14px;font-size:11px;font-weight:800;letter-spacing:.1em;color:#a8969c;text-transform:uppercase;margin-bottom:2px}
.hd div:nth-child(n+3),.ar .c{text-align:right}
.ar{padding:9px 14px;margin-top:6px;border-radius:16px;background:#ffffff0a;border:1px solid #ffffff12}
.ar.top{background:rgba(244,63,94,.12);border-color:rgba(244,63,94,.45)}
.ar .pic{width:42px;height:42px;border-radius:50%;object-fit:cover;background:#2a2024}
.ar .n{font-size:17px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ar .p{font-size:12px;color:#a8969c;margin-top:1px;font-weight:600}
.ar .c{font-size:16px;font-weight:800;white-space:nowrap}
.ar .c small{display:block;font-size:11px;color:#8a7a80;font-weight:600}
.ar .c.dim{color:#7a6a70}
.ar .c.g{color:#fb7185}
"""


