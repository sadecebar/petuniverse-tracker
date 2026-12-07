"""Dashboard: a web page on this PC (http://localhost:8787) showing whether the bot is on,
where it runs, which servers use it and what each one tracks. Only reachable from this PC."""
import html
import logging
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone

import config
import db
import render

log = logging.getLogger("dashboard")
PORT = int(os.environ.get("DASHBOARD_PORT") or 8787)
# 127.0.0.1 = this PC only. In Docker it is 0.0.0.0 inside the container, and docker-compose.yml
# publishes the port on the host's 127.0.0.1 only, so it is still not reachable from outside.
HOST = os.environ.get("DASHBOARD_HOST") or "127.0.0.1"


def ago(t):
    if not t:
        return "never"
    s = int(time.time() - t)
    if s < 90:
        return f"{s}s ago"
    if s < 5400:
        return f"{s // 60} min ago"
    return f"{s // 3600}h {s % 3600 // 60}m ago"


_procs = {}       # pid -> psutil.Process (kept so CPU % is measured between page loads)
_sizes = {"at": 0.0, "venv": 0}


def mb(b):
    return f"{b / 1048576:.0f} MB" if b >= 10 * 1048576 else f"{b / 1048576:.1f} MB"


def folder_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def usage():
    """What the bot uses on this PC: its own process, the Chrome it draws pictures with, disk, network."""
    import psutil
    import pu
    me = psutil.Process()
    kids = me.children(recursive=True)
    alive = {me.pid: me, **{k.pid: k for k in kids}}
    for pid in list(_procs):
        if pid not in alive:
            del _procs[pid]
    for pid, pr in alive.items():
        if pid not in _procs:
            _procs[pid] = pr
            try:
                pr.cpu_percent(None)  # first call only starts the measurement
            except psutil.Error:
                pass

    def cpu_ram(prs):
        cpu = ram = 0
        for pr in prs:
            try:
                cpu += _procs[pr.pid].cpu_percent(None)
                ram += pr.memory_info().rss
            except (psutil.Error, KeyError):
                pass
        return cpu / psutil.cpu_count(), ram
    bot_cpu, bot_ram = cpu_ram([me])
    ch_cpu, ch_ram = cpu_ram(kids)
    if time.time() - _sizes["at"] > 3600:  # the Python folder rarely changes: measure once an hour
        _sizes.update(at=time.time(), venv=folder_size(config.DATA.parent / "venv"))
    db_size = sum(os.path.getsize(str(config.DB_PATH) + x) for x in ("", "-wal", "-shm")
                  if os.path.exists(str(config.DB_PATH) + x))
    log_size = sum(os.path.getsize(config.DATA / f) for f in os.listdir(config.DATA) if f.startswith("bot.log"))
    vm = psutil.virtual_memory()
    return {
        "bot_cpu": bot_cpu, "bot_ram": bot_ram, "chrome_cpu": ch_cpu, "chrome_ram": ch_ram, "chrome_n": len(kids),
        "total_ram": bot_ram + ch_ram, "pc_ram_used": vm.used, "pc_ram_total": vm.total,
        "pc_cpu": psutil.cpu_percent(None), "db": db_size, "log": log_size, "venv": _sizes["venv"],
        "requests": pu.STATS["requests"], "traffic": pu.STATS["bytes"],
    }


def recent(bot):
    """What the bot posted in the last 12 hours, newest first, with server and channel names."""
    out = []
    for p in db.recent_posts():
        g = bot.get_guild(p["guild_id"])
        ch = bot.get_channel(p["channel_id"])
        out.append({"t": p["t"], "img": p.get("img"), "server": g.name if g else str(p["guild_id"]),
                    "channel": f"#{ch.name}" if ch is not None and getattr(ch, "name", None) else str(p["channel_id"]),
                    "kind": p["kind"], "what": p["what"]})
    return out


def recent_cmds(bot):
    """Who ran which command in the last 12 hours, newest first."""
    out = []
    for c in db.recent_cmds():
        g = bot.get_guild(c["guild_id"])
        ch = bot.get_channel(c["channel_id"])
        out.append({**c, "server": g.name if g else str(c["guild_id"]),
                    "channel": f"#{ch.name}" if ch is not None and getattr(ch, "name", None) else ""})
    return out


def os_name():
    if platform.system() == "Windows":  # Windows 11 still reports release "10"; the build number tells
        try:
            return "Windows 11" if int(platform.version().split(".")[-1]) >= 22000 else "Windows 10"
        except ValueError:
            pass
    return f"{platform.system()} {platform.release()}"


def snapshot(bot):
    """Everything the dashboard shows, as plain data."""
    import hatches
    war = sys.modules.get("war")
    rub = sys.modules.get("rubies")
    servers = []
    for g in sorted(bot.guilds, key=lambda g: g.name.lower()):
        gid = g.id
        w = db.q("SELECT clan_name FROM war WHERE guild_id=? ORDER BY clan_name", gid)
        rt = db.q("SELECT kind, name FROM rubies_targets WHERE guild_id=?", gid)
        servers.append({
            "id": gid, "name": g.name, "members": g.member_count or 0,
            "clans": [r["clan_name"] for r in db.q("SELECT clan_name FROM hatch_clans WHERE guild_id=?", gid)],
            "players": [r["username"] for r in db.q("SELECT username FROM hatch_players WHERE guild_id=?", gid)],
            "links": len(db.q("SELECT 1 FROM links WHERE guild_id=?", gid)),
            "war": ", ".join(r["clan_name"] for r in w) or None,
            "rubies": [("🛡️ " if r["kind"] == "clan" else "") + r["name"] for r in rt],
            "tz": str(db.tz(gid)), "err": db.get(f"err:{gid}"),
        })
    return {
        "online": bot.is_ready(), "user": str(bot.user), "latency_ms": round(bot.latency * 1000) if math.isfinite(bot.latency) and bot.latency else "–",
        "started": bot.started, "pc": platform.node(), "os": os_name(),
        "pid": os.getpid(), "data": str(config.DATA), "code": str(config.HERE),
        "hatch_last": hatches.STATUS["last_ok"], "hatch_posted": hatches.STATUS["posted"],
        "hatch_err": hatches.STATUS["last_error"],
        "war_last": war.STATUS["last_round"] if war else 0,
        "war_phase": war.phase_text(False) if war else "",
        "rubies_last": rub.STATUS["last_round"] if rub else 0,
        "pictures": render._count[0], "servers": servers, "use": usage(),
        "posts": recent(bot), "cmds": recent_cmds(bot),
    }


# ------------------------------------------------------------------ web view
def reply_cell(c):
    """What the bot answered to a command: normal = a picture, amber = text only, red = failed or nothing sent."""
    r = c.get("reply")
    if not r:
        return "<td class='sub'>–</td>"
    cls = "err" if (not c["ok"] or r.startswith("⚠️")) else ("warn" if "🖼️" not in r else "")
    return f"<td class='rp {cls}'>{html.escape(r)}</td>"


def page(s):
    e = lambda x: html.escape(str(x))
    feed_ok = s["hatch_last"] and time.time() - s["hatch_last"] < 300
    u = s["use"]
    if s["posts"]:
        def pic(p):
            if not p.get("img"):
                return "<span class='sub'>–</span>"
            u = "/posted/" + e(p["img"])
            return f"<a href='{u}' target='_blank'><img class='th' src='{u}' loading='lazy'></a>"
        pr = "".join(f"<tr><td>{datetime.fromtimestamp(p['t']):%H:%M}<small>{ago(p['t'])}</small></td>"
                     f"<td>{e(p['kind'])}</td><td>{e(p['server'])}<small>{e(p['channel'])}</small></td>"
                     f"<td>{e(p['what'])}</td><td>{pic(p)}</td></tr>" for p in s["posts"][:200])
        post_rows = (f"<div style='max-height:620px;overflow:auto;border-radius:14px'><table><tr><th>When</th><th>What</th>"
                     f"<th>Where</th><th>Details</th><th>Picture (click = full size)</th></tr>{pr}</table></div>")
    else:
        post_rows = "<p class='sub'>Nothing posted yet in the last 12 hours.</p>"
    if s["cmds"]:
        cr = "".join(f"<tr><td>{datetime.fromtimestamp(c['t']):%H:%M}<small>{ago(c['t'])}</small></td>"
                     f"<td><b>{e(c['cmd'])}</b>{'' if c['ok'] else ' <span class=err>(failed)</span>'}<small>{e(c['opts'])}</small></td>"
                     f"<td>{e(c['user'])}<small>id {c['user_id']}</small></td>"
                     f"<td>{e(c['server'])}<small>{e(c['channel'])}</small></td>"
                     f"{reply_cell(c)}</tr>" for c in s["cmds"][:300])
        cmd_rows = (f"<div style='max-height:420px;overflow:auto;border-radius:14px'><table><tr><th>When</th><th>Command</th>"
                    f"<th>Who</th><th>Where</th><th>What the bot answered</th></tr>{cr}</table></div>"
                    f"<p class='sub' style='margin:8px 0 0'>🖼️ = a picture · 💬 = a text message (amber: text only, "
                    f"red: failed or no answer), so odd answers are easy to spot.</p>")
    else:
        cmd_rows = "<p class='sub'>No commands used yet in the last 12 hours.</p>"
    rows = ""
    for sv in s["servers"]:
        hatch = ", ".join(sv["clans"] + [f"@{p}" for p in sv["players"]]) or "–"
        rows += (f"<tr><td><b>{e(sv['name'])}</b><small>{sv['members']} members · {e(sv['tz'])}</small></td>"
                 f"<td>{e(hatch)}</td><td>{sv['links'] or '–'}</td><td>{e(sv['war'] or '–')}</td>"
                 f"<td>{e(', '.join(sv['rubies']) or '–')}</td>"
                 f"<td class='err'>{e(sv['err'] or '')}</td></tr>")
    return f"""<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="30">
<title>PetUniverse Tracker · dashboard</title><style>
body{{margin:0;font-family:Segoe UI,system-ui,sans-serif;background:#0d0c12;color:#eee}}
.wrap{{max-width:1100px;margin:30px auto;padding:0 20px}}
h1{{font-size:26px;margin:0 0 4px}} .sub{{color:#9a9ab0;margin-bottom:20px}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:50%;background:{'#3ddc97' if feed_ok else '#f59e0b'};margin-right:8px}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:22px}}
.t{{background:#ffffff0b;border:1px solid #ffffff14;border-radius:14px;padding:14px 16px}}
.t .k{{font-size:12px;color:#9a9ab0;text-transform:uppercase;letter-spacing:.08em}} .t .v{{font-size:20px;font-weight:700;margin-top:4px}}
.t small{{display:block;color:#9a9ab0;font-size:12px;margin-top:2px;overflow-wrap:anywhere}}
table{{width:100%;border-collapse:collapse;background:#ffffff08;border-radius:14px;overflow:hidden}}
th,td{{text-align:left;padding:10px 12px;border-bottom:1px solid #ffffff10;font-size:14px;vertical-align:top}}
th{{color:#9a9ab0;font-size:12px;text-transform:uppercase;letter-spacing:.08em}}
td small{{display:block;color:#9a9ab0;font-size:12px}} .err{{color:#fca5a5}} td.warn{{color:#fcd34d}} td.rp{{max-width:420px;overflow-wrap:anywhere}}
.th{{height:90px;max-width:220px;object-fit:contain;border-radius:8px;background:#ffffff08;display:block}}
.th:hover{{outline:2px solid #3ddc97}}
</style></head><body><div class="wrap">
<h1><span class="dot"></span>PetUniverse Tracker</h1>
<div class="sub">{e(s['user'])} · page refreshes every 30 s · updated {datetime.now():%H:%M:%S}</div>
<div class="grid">
 <div class="t"><div class="k">Online since</div><div class="v">{ago(s['started']).replace(' ago', '')}</div><small>ping {s['latency_ms']} ms</small></div>
 <div class="t"><div class="k">Runs on</div><div class="v">{e(s['pc'])}</div><small>{e(s['os'])} · process {s['pid']}</small></div>
 <div class="t"><div class="k">Hatch feed</div><div class="v">{ago(s['hatch_last'])}</div><small>{s['hatch_posted']} posted since start</small></div>
 <div class="t"><div class="k">War · Rubies</div><div class="v" style="font-size:16px">{ago(s['war_last'])} · {ago(s['rubies_last'])}</div><small>{s['pictures']} pictures drawn{('<br>⚔️ ' + e(s['war_phase'])) if s['war_phase'] else ''}</small></div>
</div>
<h2 style="font-size:18px">💻 What it uses on this PC</h2>
<div class="grid">
 <div class="t"><div class="k">Bot (Python)</div><div class="v">{mb(u['bot_ram'])}</div><small>CPU {u['bot_cpu']:.1f}%</small></div>
 <div class="t"><div class="k">Chrome for pictures</div><div class="v">{mb(u['chrome_ram'])}</div><small>CPU {u['chrome_cpu']:.1f}% · {u['chrome_n']} processes (starts when the first picture is drawn)</small></div>
 <div class="t"><div class="k">Together</div><div class="v">{mb(u['total_ram'])}</div><small>{u['total_ram'] / u['pc_ram_total'] * 100:.1f}% of your {u['pc_ram_total'] / 1073741824:.0f} GB RAM</small></div>
 <div class="t"><div class="k">Your whole PC</div><div class="v">CPU {u['pc_cpu']:.0f}%</div><small>RAM {u['pc_ram_used'] / 1073741824:.1f} / {u['pc_ram_total'] / 1073741824:.0f} GB used</small></div>
 <div class="t"><div class="k">Disk</div><div class="v">{mb(u['db'] + u['log'] + u['venv'])}</div><small>database {mb(u['db'])} · log {mb(u['log'])} · Python &amp; libraries {mb(u['venv'])}</small></div>
 <div class="t"><div class="k">Internet</div><div class="v">{mb(u['traffic'])}</div><small>{u['requests']} requests to petsuniverse.org since start (+ pictures sent to Discord)</small></div>
</div>
{f"<p class='err'>⚠️ Last feed problem: {e(s['hatch_err'])}</p>" if s['hatch_err'] else ""}
<h2 style="font-size:18px">📨 Posted in the last 12 hours ({len(s['posts'])})</h2>
{post_rows}
<h2 style="font-size:18px">⌨️ Commands in the last 12 hours ({len(s['cmds'])})</h2>
{cmd_rows}
<h2 style="font-size:18px">{len(s['servers'])} server(s)</h2>
<table><tr><th>Server</th><th>🥚 Hatches</th><th>🔔 Pings</th><th>⚔️ War</th><th>💎 Rubies</th><th>Problem</th></tr>{rows}</table>
<p class="sub" style="margin-top:20px">Code: {e(s['code'])}<br>Data &amp; log: {e(s['data'])}</p>
</div></body></html>"""


async def start_web(bot):
    from aiohttp import web

    async def index(_req):
        return web.Response(text=page(snapshot(bot)), content_type="text/html")

    async def posted(req):
        name = req.match_info["name"]
        f = db.POST_IMGS / name
        if "/" in name or "\\" in name or ".." in name or not f.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(f)

    async def healthz(_req):  # for Docker / monitoring: 200 once the bot is connected to Discord, else 503
        ok = bot.is_ready()
        return web.Response(text="ok" if ok else "starting", status=200 if ok else 503)

    app = web.Application()
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/", index)
    app.router.add_get("/posted/{name}", posted)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        await web.TCPSite(runner, HOST, PORT).start()
        log.info("dashboard page: http://%s:%d", "localhost" if HOST == "127.0.0.1" else HOST, PORT)
    except OSError as ex:
        log.warning("dashboard page could not start on port %d: %s", PORT, ex)
