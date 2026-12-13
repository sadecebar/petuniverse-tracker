"""PetUniverse Tracker: one Discord bot for hatches, clan war and rubies.

Run:  python bot.py      (the token is read from the .env file in this folder)
"""
import asyncio
import hashlib
import json
import logging
import sys
import time
from logging.handlers import RotatingFileHandler

import discord
from discord import app_commands

import config
import db
import pu
import render

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout),
                              RotatingFileHandler(config.LOG_PATH, maxBytes=2_000_000, backupCount=3, encoding="utf-8")])
logging.getLogger("discord").setLevel(logging.WARNING)
logging.getLogger("discord.client").setLevel(logging.ERROR)  # no voice: its missing-library warnings are noise
logging.getLogger("aiohttp.access").setLevel(logging.WARNING)  # the dashboard page loads every 30 s: no log line each time
log = logging.getLogger("bot")


class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())  # no privileged intents needed
        self.tree = app_commands.CommandTree(self)
        self.tasks = []
        self.started = time.time()

    async def setup_hook(self):
        import replies
        replies.install()  # note what each command answers, for the dashboard
        import hatches
        self.hatch = hatches.HatchTracker(self)
        hatches.setup(self, self.hatch)
        for mod in ("war", "rubies", "stats", "warhistory", "tophour"):  # added as they are built
            try:
                m = __import__(mod)
                m.setup(self)  # the commands stay listed; the trackers are not started
            except ModuleNotFoundError as e:
                if e.name != mod:
                    raise
        add_status(self)
        import closing  # the website closed its API: no automatic posts, the bot is shutting down
        closing.setup(self)
        import dashboard
        await dashboard.start_web(self)
        await self.sync_commands()

    async def sync_commands(self):
        """Upload the command list to Discord, but only when it changed."""
        if config.DEV_GUILD:
            g = discord.Object(id=config.DEV_GUILD)
            self.tree.copy_global_to(guild=g)
            await self.tree.sync(guild=g)
            log.info("commands synced to the test server")
        sig = hashlib.sha1(json.dumps([c.to_dict(self.tree) for c in self.tree.get_commands()],
                                      sort_keys=True, default=str).encode()).hexdigest()
        if db.get("cmd_sig") != sig:
            await self.tree.sync()
            db.put("cmd_sig", sig)
            log.info("commands synced globally")

    async def on_ready(self):
        log.info("online as %s in %d servers", self.user, len(self.guilds))

    async def on_app_command_completion(self, i: discord.Interaction, cmd):
        log_command(i, cmd, True)

    async def on_guild_join(self, g):
        log.info("added to server %s (%s)", g.name, g.id)

    async def on_guild_remove(self, g):
        log.info("removed from server %s (%s), forgetting its settings", g.name, g.id)
        db.forget_guild(g.id)


def describe_opts(i):
    """The options a command was run with, readable: 'clan:Sade channel:#hatches'."""
    out = []
    for k, v in vars(i.namespace).items():
        if hasattr(v, "display_name"):  # a member / user
            v = f"@{v.display_name}"
        elif hasattr(v, "mention") and hasattr(v, "name"):  # a channel
            v = f"#{v.name}"
        elif hasattr(v, "name") and hasattr(v, "value"):  # a choice
            v = v.name
        out.append(f"{k}:{v}")
    return " ".join(out)


def log_command(i, cmd, ok):
    try:
        name = "/" + (cmd.qualified_name if cmd else (i.command.qualified_name if i.command else "?"))
        import replies
        db.log_cmd(i.guild_id or 0, i.channel_id or 0, i.user.id, str(i.user), name, describe_opts(i), ok,
                   replies.take(i.token) or "⚠️ no answer sent")
    except Exception:
        log.exception("command log failed")


def add_status(bot):
    @bot.tree.command(name="status", description="What this server tracks and when it last posted")
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    async def status(i: discord.Interaction):
        import hatches
        gid = i.guild_id
        ok = hatches.STATUS["last_ok"]
        import closing
        lines = ["**PetUniverse Tracker · status**",
                 f"📢 Automatic posts are off. The bot closes <t:{closing.CLOSE_AT}:R>.",
                 f"🥚 Hatch feed: last read {f'<t:{int(ok)}:R>' if ok else 'not yet'}"]
        n_c = len(db.q("SELECT 1 FROM hatch_clans WHERE guild_id=?", gid))
        n_p = len(db.q("SELECT 1 FROM hatch_players WHERE guild_id=?", gid))
        n_l = len(db.q("SELECT 1 FROM links WHERE guild_id=?", gid))
        lines.append(f"   {n_c} clan(s), {n_p} player(s), {n_l} ping link(s) here · `/hatches list` for details")
        for mod in ("war", "rubies"):
            m = sys.modules.get(mod)
            if m and hasattr(m, "status_line"):
                lines.append(m.status_line(gid))
        err = db.get(f"err:{gid}")
        if err:
            lines.append(f"⚠️ Last problem here: {err}")
        if hatches.STATUS["last_error"]:
            lines.append(f"⚠️ Last feed problem: {hatches.STATUS['last_error']}")
        lines.append(f"🕒 Time zone: **{db.tz(gid)}** (`/timezone`) · online since <t:{int(bot.started)}:R>")
        await i.response.send_message("\n".join(lines), ephemeral=True)

    @bot.tree.command(name="timezone", description="The time zone for times on the cards and for 'today'")
    @app_commands.describe(zone="For example Europe/Stockholm, Europe/London, America/New_York, UTC")
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    async def timezone_(i: discord.Interaction, zone: str):
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(zone)
        except Exception:
            return await i.response.send_message(f"**{zone}** isn't a time zone I know. Pick one from the list.",
                                                 ephemeral=True)
        db.put(f"tz:{i.guild_id}", zone)
        await i.response.send_message(f"✅ Times now use **{zone}**.", ephemeral=True)

    @timezone_.autocomplete("zone")
    async def _ac_tz(i: discord.Interaction, cur: str):
        from zoneinfo import available_timezones
        zs = sorted(z for z in available_timezones() if "/" in z and not z.startswith(("Etc/", "SystemV/"))) + ["UTC"]
        cur = cur.lower().replace(" ", "_")
        return [app_commands.Choice(name=z, value=z) for z in zs if cur in z.lower()][:25]

    @bot.tree.error
    async def on_error(i: discord.Interaction, err: app_commands.AppCommandError):
        if not isinstance(err, app_commands.CommandOnCooldown):
            log.error("command %s failed: %r", i.command and i.command.qualified_name, err, exc_info=err)
        msg = "Something went wrong, try again in a minute."
        if isinstance(err, app_commands.CommandOnCooldown):
            msg = f"Slow down a little, try again in {err.retry_after:.0f}s."
        try:
            if i.response.is_done():
                await i.followup.send(msg, ephemeral=True)
            else:
                await i.response.send_message(msg, ephemeral=True)
        except Exception:
            pass
        log_command(i, i.command, False)  # after the answer, so the dashboard shows what the user saw


async def main():
    if not config.TOKEN:
        print("No bot token. Put DISCORD_TOKEN=... in", config.HERE / ".env")
        sys.exit(2)
    bot = Bot()
    try:
        await bot.start(config.TOKEN)
    finally:
        for t in bot.tasks:
            t.cancel()
        await render.close()
        await pu.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
