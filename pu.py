"""petsuniverse.org + Roblox lookups, shared by every tracker and every server.

One request at a time with a small gap, so the site never sees a burst from us; 429 answers
("too many requests") are waited out. Clan member lists and the value list are cached.
"""
import asyncio
import json
import logging
import time
from urllib.parse import quote

import aiohttp

log = logging.getLogger("site")
BASE = "https://petsuniverse.org"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
GAP_S = 1.0

_session = None
_lock = asyncio.Lock()
_last = [0.0]
_members = {}    # clan_id -> {"at": t, "list": [...], "clan": {...}}
_values = {"at": 0.0, "items": []}
_heads = {}      # uid -> (t, url)
STATS = {"requests": 0, "bytes": 0}  # site traffic since start (for the dashboard)


class SiteError(Exception):
    pass


async def session():
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30))
    return _session


async def api(query, referer="/"):
    """GET /api/public.php?<query> -> dict. Raises SiteError when the site can't answer."""
    s = await session()
    async with _lock:
        for attempt in range(4):
            wait = GAP_S - (time.monotonic() - _last[0])
            if wait > 0:
                await asyncio.sleep(wait)
            _last[0] = time.monotonic()
            try:
                async with s.get(f"{BASE}/api/public.php?{query}", headers={
                        "User-Agent": UA, "Referer": BASE + referer, "Accept": "application/json"}) as r:
                    if r.status == 429 or r.status >= 500:
                        delay = 5 * (attempt + 1)
                        log.warning("site %s for %s, waiting %ss", r.status, query[:60], delay)
                        await asyncio.sleep(delay)
                        continue
                    if r.status != 200:
                        raise SiteError(f"site answered {r.status}")
                    body = await r.text()
                    STATS["requests"] += 1
                    STATS["bytes"] += len(body)
                    return json.loads(body)
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                if attempt == 3:
                    raise SiteError(str(e)[:120] or type(e).__name__)
                await asyncio.sleep(3 * (attempt + 1))
        raise SiteError("site is busy (too many requests)")


# ------------------------------------------------------------------ clans
async def find_clan(text):
    """(clan, suggestions): the clan whose name or tag is exactly `text` (case ignored), else
    None and up to 5 close matches."""
    text = (text or "").strip()
    hits = (await api("r=clans&q=" + quote(text), "/clans")).get("list") or []
    low = text.lower()
    exact = next((c for c in hits if c.get("name", "").lower() == low), None) or \
        next((c for c in hits if c.get("tag", "").lower() == low), None)
    return exact, hits[:5]


async def clan(clan_id):
    """The clan page: {"id", "name", "tag", "points", "members": [{u, n, d, r, c, p}], ...}."""
    return (await api("r=clan&id=" + quote(clan_id), "/clans")).get("clan") or {}


async def clan_members(clan_id, max_age=None):
    """Member list of a clan, cached. The site sometimes returns an empty list: then the last
    good one is kept. Returns (members, clan_dict)."""
    from config import CLAN_REFRESH_S
    max_age = CLAN_REFRESH_S if max_age is None else max_age
    c = _members.get(clan_id)
    if c and time.time() - c["at"] < max_age:
        return c["list"], c["clan"]
    try:
        d = await clan(clan_id)
        ms = d.get("members") or []
        if ms:
            _members[clan_id] = {"at": time.time(), "list": ms, "clan": d}
            try:  # also on disk, so a restart while the site shows no list doesn't lose it
                import db
                db.put(f"members:{clan_id}", {"at": time.time(), "list": ms,
                                              "clan": {k: v for k, v in d.items() if k != "members"}})
            except Exception:
                pass
            return ms, d
        log.info("clan %s: site shows no member list right now", clan_id)
    except SiteError as e:
        log.warning("clan %s lookup failed: %s", clan_id, e)
    if not c:  # nothing in memory (e.g. just restarted): the last good list saved on disk
        try:
            import db
            saved = db.get(f"members:{clan_id}")
        except Exception:
            saved = None
        if saved and saved.get("list"):
            c = _members[clan_id] = {"at": 0.0, "list": saved["list"], "clan": saved.get("clan") or {}}
            log.info("clan %s: using the saved member list (%d)", clan_id, len(c["list"]))
    if c:
        c["at"] = time.time() - max_age + 60  # ask again in a minute
        return c["list"], c["clan"]
    return [], {}


async def find_player(text):
    """(player, suggestions): the player whose Roblox name or display name is exactly `text`
    (case ignored), else None and up to 5 close matches."""
    text = (text or "").strip().lstrip("@")
    hits = (await api("r=players&q=" + quote(text), "/players")).get("list") or []
    low = text.lower()
    exact = next((x for x in hits if str(x.get("name", "")).lower() == low), None) or \
        next((x for x in hits if str(x.get("display", "")).lower() == low), None)
    return exact, hits[:5]


async def player(uid):
    """The player page: {"player": {...stats, ranks}, "clan", "war", "hatches", ...} or {} if unknown."""
    d = await api("r=player&id=" + quote(str(uid)), f"/player/{uid}")
    return d if d.get("ok") else {}


BATTLE = {"b": None, "at": 0.0}  # the site's current/last clan war: id, name, start, end, next


async def season_clans():
    d = await api("r=clans&sort=season", "/clans")
    if isinstance(d.get("battle"), dict):
        BATTLE.update(b=d["battle"], at=time.time())
    return d.get("list") or []


async def battle(max_age=900):
    """The clan war as the site shows it (re-read at most every 15 minutes)."""
    if time.time() - BATTLE["at"] > max_age:
        try:
            await season_clans()
        except SiteError:
            pass
    return BATTLE["b"]


# ------------------------------------------------------------------ hatches
async def hatch_feed(q="", limit=60):
    return (await api(f"r=hatches&limit={limit}&kind=pets&q={quote(q)}", "/hatches")).get("list") or []


async def values():
    if time.time() - _values["at"] > 600 or not _values["items"]:
        try:
            d = await api("r=values", "/values")
            if d.get("ok"):
                _values.update(at=time.time(), items=d.get("items") or [])
        except SiteError as e:
            log.warning("value list failed: %s", e)
    return _values["items"]


async def value_of(name):
    items = await values()
    return next((i for i in items if i.get("name") == name and str(i.get("k", "")).startswith("P:")), None) \
        or next((i for i in items if i.get("name") == name), {}) or {}


# ------------------------------------------------------------------ roblox
async def roblox_user(name):
    """Roblox username -> {"id", "name", "displayName"} or None."""
    s = await session()
    try:
        async with s.post("https://users.roblox.com/v1/usernames/users",
                          json={"usernames": [name.strip()], "excludeBannedUsers": False},
                          headers={"User-Agent": UA}) as r:
            d = await r.json()
        return (d.get("data") or [None])[0]
    except Exception as e:
        log.warning("roblox lookup failed for %s: %s", name, e)
        raise SiteError("Roblox didn't answer, try again in a minute")


async def headshots(uids):
    """{uid: image url} for Roblox user ids (cached for a day)."""
    uids = [int(u) for u in uids if u]
    out, need = {}, []
    for u in uids:
        c = _heads.get(u)
        if c and time.time() - c[0] < 86400:
            out[u] = c[1]
        else:
            need.append(u)
    s = await session()
    for i in range(0, len(need), 100):
        part = need[i:i + 100]
        try:
            async with s.get("https://thumbnails.roblox.com/v1/users/avatar-headshot?size=150x150&format=Png"
                             "&isCircular=false&userIds=" + ",".join(map(str, part)),
                             headers={"User-Agent": UA}) as r:
                d = await r.json()
            for x in d.get("data") or []:
                _heads[int(x["targetId"])] = (time.time(), x.get("imageUrl"))
                out[int(x["targetId"])] = x.get("imageUrl")
        except Exception as e:
            log.warning("headshots failed: %s", e)
    return out


async def asset_icons(ids):
    """{asset id: image url} for Roblox asset ids (clan icons), cached for a day."""
    ids = [int(i) for i in ids if i]
    out, need = {}, []
    for i in ids:
        c = _heads.get(("a", i))
        if c and time.time() - c[0] < 86400:
            out[i] = c[1]
        else:
            need.append(i)
    if need:
        s = await session()
        try:
            async with s.get("https://thumbnails.roblox.com/v1/assets?returnPolicy=PlaceHolder&size=150x150"
                             "&format=Png&isCircular=false&assetIds=" + ",".join(map(str, need)),
                             headers={"User-Agent": UA}) as r:
                d = await r.json()
            for x in d.get("data") or []:
                _heads[("a", int(x["targetId"]))] = (time.time(), x.get("imageUrl"))
                out[int(x["targetId"])] = x.get("imageUrl")
        except Exception as e:
            log.warning("asset icons failed: %s", e)
    return out


async def clan_fresh(clan_id, tries=3):
    """The clan page right now, asking again when the site returns no member list."""
    d = {}
    for n in range(tries):
        try:
            d = await clan(clan_id)
        except SiteError as e:
            log.warning("clan %s failed: %s", clan_id, e)
        if d.get("members"):
            _members[clan_id] = {"at": time.time(), "list": d["members"], "clan": d}
            return d
        if n < tries - 1:
            await asyncio.sleep(5)
    return d


async def close():
    if _session and not _session.closed:
        await _session.close()
