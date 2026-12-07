"""All settings and state in one small SQLite file. Every table is per server (guild_id)."""
import json
import sqlite3
import time

from config import DATA, DB_PATH

POST_IMGS = DATA / "posted"  # copies of posted pictures for the dashboard (deleted after 12 h)

SCHEMA = """
CREATE TABLE IF NOT EXISTS hatch_clans (
  guild_id INTEGER, clan_id TEXT, clan_name TEXT, channel_id INTEGER,
  PRIMARY KEY (guild_id, clan_id));
CREATE TABLE IF NOT EXISTS hatch_players (
  guild_id INTEGER, uid INTEGER, username TEXT, channel_id INTEGER,
  PRIMARY KEY (guild_id, uid));
CREATE TABLE IF NOT EXISTS links (
  guild_id INTEGER, uid INTEGER, username TEXT, user_id INTEGER,
  PRIMARY KEY (guild_id, uid, user_id));
CREATE TABLE IF NOT EXISTS war (
  guild_id INTEGER, clan_id TEXT, clan_name TEXT, channel_id INTEGER,
  PRIMARY KEY (guild_id, clan_id));
CREATE TABLE IF NOT EXISTS rubies (
  guild_id INTEGER PRIMARY KEY, channel_id INTEGER, every_h INTEGER DEFAULT 4, last_post REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS rubies_targets (
  guild_id INTEGER, kind TEXT, ref TEXT, name TEXT,
  PRIMARY KEY (guild_id, kind, ref));
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS war_results (
  war_id TEXT, war_name TEXT, war_end INTEGER, uid INTEGER, name TEXT, display TEXT,
  points REAL, war_place INTEGER, players INTEGER, clan_place INTEGER, clan_size INTEGER,
  clan_id TEXT, clan_name TEXT, clan_tag TEXT, clan_rank INTEGER, clan_points REAL,
  PRIMARY KEY (war_id, uid));
CREATE INDEX IF NOT EXISTS war_results_uid ON war_results(uid, war_end);
CREATE TABLE IF NOT EXISTS cmds (
  t REAL, guild_id INTEGER, channel_id INTEGER, user_id INTEGER, user TEXT, cmd TEXT, opts TEXT, ok INTEGER, reply TEXT);
CREATE TABLE IF NOT EXISTS posts (
  t REAL, guild_id INTEGER, channel_id INTEGER, kind TEXT, what TEXT);
"""

_con = None


def con():
    global _con
    if _con is None:
        _con = sqlite3.connect(DB_PATH, isolation_level=None)  # autocommit
        _con.row_factory = sqlite3.Row
        _con.execute("PRAGMA journal_mode=WAL")
        _con.executescript(SCHEMA)
        sql = (_con.execute("SELECT sql FROM sqlite_master WHERE name='war'").fetchone() or [""])[0]
        if "guild_id INTEGER PRIMARY KEY" in sql:  # older databases: one war clan per server -> several
            _con.executescript("""
              CREATE TABLE war_new (guild_id INTEGER, clan_id TEXT, clan_name TEXT, channel_id INTEGER,
                                    PRIMARY KEY (guild_id, clan_id));
              INSERT INTO war_new SELECT guild_id, clan_id, clan_name, channel_id FROM war;
              DROP TABLE war;
              ALTER TABLE war_new RENAME TO war;""")
        cols = [r[1] for r in _con.execute("PRAGMA table_info(posts)").fetchall()]
        if "img" not in cols:  # older databases: add the picture column
            _con.execute("ALTER TABLE posts ADD COLUMN img TEXT")
        if "reply" not in [r[1] for r in _con.execute("PRAGMA table_info(cmds)").fetchall()]:  # older: what the bot answered
            _con.execute("ALTER TABLE cmds ADD COLUMN reply TEXT")
    return _con


def q(sql, *args):
    return [dict(r) for r in con().execute(sql, args).fetchall()]


def x(sql, *args):
    return con().execute(sql, args).rowcount


def get(k, default=None):
    r = con().execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
    return json.loads(r[0]) if r else default


def put(k, v):
    con().execute("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v)))


def forget_guild(gid):
    """The bot was removed from a server: drop everything of that server."""
    for t in ("hatch_clans", "hatch_players", "links", "war", "rubies", "rubies_targets", "posts", "cmds"):
        x(f"DELETE FROM {t} WHERE guild_id=?", gid)
    x("DELETE FROM kv WHERE k=?", f"war_trend:{gid}")


POSTS_KEEP_S = 12 * 3600  # the dashboard shows the last 12 hours; older entries are deleted


def log_post(gid, channel_id, kind, what, png=None):
    """Remember a post for the dashboard, with a copy of its picture (both kept 12 hours)."""
    try:
        img = None
        if png:
            import uuid
            POST_IMGS.mkdir(exist_ok=True)
            img = f"{int(time.time())}_{uuid.uuid4().hex[:8]}.png"
            (POST_IMGS / img).write_bytes(png)
        x("INSERT INTO posts(t, guild_id, channel_id, kind, what, img) VALUES (?,?,?,?,?,?)",
          time.time(), gid, channel_id, kind, (what or "")[:200], img)
        prune_posts()
    except Exception:
        pass


def prune_posts():
    """Delete list entries and picture copies older than 12 hours."""
    cut = time.time() - POSTS_KEEP_S
    x("DELETE FROM posts WHERE t < ?", cut)
    if POST_IMGS.exists():
        keep = {r["img"] for r in q("SELECT img FROM posts WHERE img IS NOT NULL")}
        for f in POST_IMGS.glob("*.png"):
            try:
                if f.name not in keep and f.stat().st_mtime < time.time() - 60:
                    f.unlink()
            except OSError:
                pass


def log_cmd(gid, channel_id, user_id, user, cmd, opts, ok=True, reply=""):
    """Remember who ran which command and what the bot answered, for the dashboard (kept 12 hours)."""
    try:
        x("INSERT INTO cmds (t, guild_id, channel_id, user_id, user, cmd, opts, ok, reply) VALUES (?,?,?,?,?,?,?,?,?)",
          time.time(), gid, channel_id, user_id, user[:60], cmd[:60], (opts or "")[:200], 1 if ok else 0, (reply or "")[:400])
        x("DELETE FROM cmds WHERE t < ?", time.time() - POSTS_KEEP_S)
    except Exception:
        pass


def recent_cmds():
    x("DELETE FROM cmds WHERE t < ?", time.time() - POSTS_KEEP_S)
    return q("SELECT * FROM cmds ORDER BY t DESC")


def recent_posts():
    prune_posts()
    return q("SELECT * FROM posts ORDER BY t DESC")


def tz(gid):
    """The server's time zone (set with /timezone), UTC by default."""
    from zoneinfo import ZoneInfo
    try:
        return ZoneInfo(get(f"tz:{gid}") or "UTC")
    except Exception:
        return ZoneInfo("UTC")


def now():
    return time.time()
