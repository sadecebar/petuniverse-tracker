"""Paths and settings. The token is read from the .env file next to this one."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
# data (database, logs) lives outside OneDrive: a synced database can get corrupted
DATA = Path(os.environ.get("PUT_DATA") or Path(os.environ.get("LOCALAPPDATA", HERE)) / "PetUniverseTracker" / "data")
DATA.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "bot.sqlite3"
LOG_PATH = DATA / "bot.log"


def _load_env():
    f = HERE / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
TOKEN = os.environ.get("DISCORD_TOKEN", "").strip()
# optional: a server id where commands show up instantly while testing
DEV_GUILD = int(os.environ.get("DEV_GUILD_ID") or 0) or None

HATCH_EVERY_S = 60          # how often the hatch feed is read
CLAN_REFRESH_S = 20 * 60    # how often a clan's member list is refreshed
MAX_HATCHES_PER_ROUND = 15  # per server per minute, so a busy clan can't flood a channel
