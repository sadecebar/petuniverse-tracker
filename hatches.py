"""🥚 Hatches: every rare hatch by a tracked clan's members or a tracked player, as a picture card.
Linked Discord users get pinged when their account hatches.

One read of the site's newest-hatches feed per minute covers every server: each hatch carries
the player's Roblox id, which is matched against the tracked clans' member ids and players.
"""
import io
import logging
import time
from datetime import datetime, timezone

import discord
from discord import app_commands

import db
import hatchcard
import pu
import render
from config import HATCH_EVERY_S, MAX_HATCHES_PER_ROUND

log = logging.getLogger("hatches")
COLORS = {"secret": 0x9B59B6, "exclusive": 0xF1C40F, "mythical": 0xE91E63, "legendary": 0xE67E22}
KEEP_SEEN = 3000
STATUS = {"last_ok": 0.0, "last_error": "", "posted": 0}


def key(h):
    return h.get("id") or f"{h.get('uid')}:{h.get('pretty')}:{h.get('serial')}"


# ------------------------------------------------------------------ the card
async def card_png(h, tag="NEW HATCH"):
    it = await pu.value_of(h.get("pretty") or h.get("pet"))
    uid = int(h.get("uid") or 0)
    avatar = (await pu.headshots([uid])).get(uid) if uid else None
    base = hatchcard.chance_text(h.get("chance"))
    mine = hatchcard.chance_text(h.get("pchance"))
    when = datetime.fromtimestamp(h.get("at") or time.time(), timezone.utc)
    c = {
        "tag": tag,
        "name": h.get("pretty") or h.get("pet"), "serial": h.get("serial"), "rarity": h.get("rarity") or "",
        "when": f"{when:%d %b %Y · %H:%M} UTC",
        "value": hatchcard.short(it.get("rap")), "exists": hatchcard.short(it.get("ex")),
        "odds": base or hatchcard.odds_text(it.get("od")),
        "pchance": mine if mine and mine != base else None,
        "luck": hatchcard.luck_text(h.get("luck")), "sluck": hatchcard.luck_text(h.get("sluck")),
        "display": h.get("display") or h.get("name"), "username": h.get("name"),
        "avatar": avatar, "egg": h.get("source"),
        "eggs_opened": hatchcard.short(h.get("opened")) if h.get("opened") else None,
        "pet_icon": h.get("icon"), "pet": h.get("pet"),
    }
    return await render.render(hatchcard.build_land(c), width=1040, card_width=1000)


def text_embed(h):
    """Used only if the picture can't be drawn."""
    who = h.get("display") or h.get("name") or "?"
    lines = [f"**{who} hatched a {h.get('rarity', '')} {h.get('pretty') or h.get('pet')}!**".replace("  ", " "), "",
             f"🥚 **Egg:** `{h.get('source') or '?'}`", f"⭐ **Serial:** `#{h.get('serial')}`"]
    if h.get("chance"):
        lines.append(f"🎲 **Odds:** `{hatchcard.chance_text(h['chance'])}`")
    return discord.Embed(description="\n".join(lines), color=COLORS.get((h.get("rarity") or "").lower(), 0x5865F2))


async def send(bot, channel_id, h, png, pings=(), tag=None):
    ch = bot.get_channel(channel_id)
    if ch is None:
        try:
            ch = await bot.fetch_channel(channel_id)
        except discord.HTTPException as e:
            raise RuntimeError(f"channel {channel_id} not reachable: {e}")
    ts = datetime.fromtimestamp(h.get("at") or time.time(), timezone.utc)
    content = " ".join(f"<@{u}>" for u in pings) or None
    if tag and content:
        content = f"{tag} {content}"
    elif tag:
        content = tag
    am = discord.AllowedMentions(everyone=False, roles=False, users=True)
    if png:  # a plain picture (no embed box): Discord shows it much bigger
        await ch.send(content=content, file=discord.File(io.BytesIO(png), "hatch.png"), allowed_mentions=am)
    else:
        emb = text_embed(h)
        emb.timestamp = ts
        await ch.send(content=content, embed=emb, allowed_mentions=am)


# ------------------------------------------------------------------ the loop
class HatchTracker:
    def __init__(self, bot):
        self.bot = bot
        self.seen = db.get("hatch_seen", None)

    async def clan_uids(self, clan_ids):
        out = {}
        for cid in clan_ids:
            ms, _ = await pu.clan_members(cid)
            out[cid] = {int(m["u"]) for m in ms if m.get("u")}
        return out

    def targets_for(self, uid, clans, players, clan_uids):
        """{(guild_id, channel_id)} that want this player's hatches."""
        t = set()
        for c in clans:
            if uid in clan_uids.get(c["clan_id"], ()):
                t.add((c["guild_id"], c["channel_id"]))
        for p in players:
            if int(p["uid"]) == uid:
                t.add((p["guild_id"], p["channel_id"]))
        return t

    async def round(self):
        clans = db.q("SELECT * FROM hatch_clans")
        players = db.q("SELECT * FROM hatch_players")
        feed = await pu.hatch_feed()
        if self.seen is None:  # very first start: don't announce what happened before
            self.seen = [key(h) for h in feed]
            db.put("hatch_seen", self.seen)
            log.info("first start: %d hatches marked as seen", len(self.seen))
            return
        seen = set(self.seen)
        new = sorted([h for h in feed if key(h) not in seen], key=lambda h: h.get("at") or 0)
        if not new:
            STATUS["last_ok"] = time.time()
            return
        if clans or players:
            clan_uids = await self.clan_uids({c["clan_id"] for c in clans})
            per_guild = {}
            for h in new:
                uid = int(h.get("uid") or 0)
                targets = self.targets_for(uid, clans, players, clan_uids)
                targets = {t for t in targets if per_guild.get(t[0], 0) < MAX_HATCHES_PER_ROUND}
                if not targets:
                    continue
                png = await card_png(h)
                for gid, ch in sorted(targets):
                    per_guild[gid] = per_guild.get(gid, 0) + 1
                    pings = [r["user_id"] for r in db.q("SELECT user_id FROM links WHERE guild_id=? AND uid=?", gid, uid)]
                    try:
                        await send(self.bot, ch, h, png, pings)
                        STATUS["posted"] += 1
                        db.log_post(gid, ch, "🥚 hatch",
                                    f"{h.get('rarity', '')} {h.get('pretty') or h.get('pet')} #{h.get('serial') or '–'}"
                                    f" by {h.get('display') or h.get('name')}" + (f" · pinged {len(pings)}" if pings else ""), png)
                    except Exception as e:
                        log.warning("post to %s/%s failed: %s", gid, ch, str(e)[:150])
                        db.put(f"err:{gid}", f"hatch post failed: {str(e)[:150]}")
        self.seen = (self.seen + [key(h) for h in new])[-KEEP_SEEN:]
        db.put("hatch_seen", self.seen)
        STATUS["last_ok"] = time.time()

    async def run(self):
        import asyncio
        await self.bot.wait_until_ready()
        while not self.bot.is_closed():
            t0 = time.monotonic()
            try:
                await self.round()
            except Exception as e:
                STATUS["last_error"] = f"{datetime.now():%H:%M} {str(e)[:150]}"
                log.exception("hatch round failed")
            await asyncio.sleep(max(5, HATCH_EVERY_S - (time.monotonic() - t0)))

    async def latest_for_guild(self, gid):
        """Newest hatch this server would get (for /hatches test)."""
        clans = db.q("SELECT * FROM hatch_clans WHERE guild_id=?", gid)
        players = db.q("SELECT * FROM hatch_players WHERE guild_id=?", gid)
        clan_uids = await self.clan_uids({c["clan_id"] for c in clans})
        want = set().union(*clan_uids.values()) if clan_uids else set()
        want |= {int(p["uid"]) for p in players}
        hits = [h for h in await pu.hatch_feed() if int(h.get("uid") or 0) in want]
        if not hits:  # quiet half hour: look up the players one by one
            names = [p["username"] for p in players]
            for cid in clan_uids:
                ms, _ = await pu.clan_members(cid)
                names += [m["n"] for m in ms if m.get("n")][:10]
            for n in names[:12]:
                hits += [h for h in await pu.hatch_feed(n) if int(h.get("uid") or 0) in want]
                if hits:
                    break
        hits.sort(key=lambda h: -(h.get("at") or 0))
        if not hits:
            return None, None
        h = hits[0]
        uid = int(h["uid"])
        ch = next((c["channel_id"] for c in clans if uid in clan_uids.get(c["clan_id"], ())), None) or \
            next((p["channel_id"] for p in players if int(p["uid"]) == uid), None)
        return h, ch


# ------------------------------------------------------------------ commands
def can_post(channel, me):
    p = channel.permissions_for(me)
    missing = [n for n, ok in (("View Channel", p.view_channel), ("Send Messages", p.send_messages),
                               ("Embed Links", p.embed_links), ("Attach Files", p.attach_files)) if not ok]
    return missing


def setup(bot, tracker):
    admin = discord.Permissions(manage_guild=True)
    g = app_commands.Group(name="hatches", description="Post rare hatches from a clan or a player",
                           default_permissions=admin, guild_only=True)

    @g.command(name="add-clan", description="Post every rare hatch by this clan's members")
    @app_commands.describe(clan="The clan's name or tag, as on petsuniverse.org/clans",
                           channel="Where the hatches are posted")
    async def add_clan(i: discord.Interaction, clan: str, channel: discord.TextChannel):
        await i.response.defer(ephemeral=True)
        if miss := can_post(channel, i.guild.me):
            return await i.followup.send(f"I can't post in {channel.mention}, I'm missing: **{', '.join(miss)}**.")
        try:
            c, sugg = await pu.find_clan(clan)
        except pu.SiteError as e:
            return await i.followup.send(f"petsuniverse.org didn't answer ({e}). Try again in a minute.")
        if not c:
            tip = ", ".join(f"**{s['name']}** [{s['tag']}]" for s in sugg)
            return await i.followup.send(f"No clan called **{clan}**." + (f" Did you mean: {tip}?" if tip else ""))
        db.x("INSERT OR REPLACE INTO hatch_clans VALUES (?,?,?,?)", i.guild_id, c["id"], c["name"], channel.id)
        ms, _ = await pu.clan_members(c["id"], max_age=0)
        size = f"{len(ms)} members" if ms else "the site shows no member list right now, it will be picked up when it's back"
        await i.followup.send(f"✅ Tracking hatches of **{c['name']}** [{c['tag']}] ({size}) in {channel.mention}.\n"
                              f"Players can get pinged for their own hatches with `/link`.")

    @g.command(name="remove-clan", description="Stop posting this clan's hatches")
    async def remove_clan(i: discord.Interaction, clan: str):
        n = db.x("DELETE FROM hatch_clans WHERE guild_id=? AND (clan_id=? OR lower(clan_name)=lower(?))",
                 i.guild_id, clan, clan)
        await i.response.send_message("✅ Removed." if n else f"**{clan}** isn't tracked here.", ephemeral=True)

    @remove_clan.autocomplete("clan")
    async def _ac_clan(i: discord.Interaction, cur: str):
        rows = db.q("SELECT clan_id, clan_name FROM hatch_clans WHERE guild_id=?", i.guild_id)
        return [app_commands.Choice(name=r["clan_name"], value=r["clan_id"])
                for r in rows if cur.lower() in r["clan_name"].lower()][:25]

    @g.command(name="add-player", description="Post one player's rare hatches")
    @app_commands.describe(roblox="The player's Roblox username", channel="Where the hatches are posted")
    async def add_player(i: discord.Interaction, roblox: str, channel: discord.TextChannel):
        await i.response.defer(ephemeral=True)
        if miss := can_post(channel, i.guild.me):
            return await i.followup.send(f"I can't post in {channel.mention}, I'm missing: **{', '.join(miss)}**.")
        try:
            u = await pu.roblox_user(roblox)
        except pu.SiteError as e:
            return await i.followup.send(str(e))
        if not u:
            return await i.followup.send(f"No Roblox user called **{roblox}**. Use the username, not the display name.")
        db.x("INSERT OR REPLACE INTO hatch_players VALUES (?,?,?,?)", i.guild_id, u["id"], u["name"], channel.id)
        await i.followup.send(f"✅ Tracking hatches of **{u['displayName']}** (@{u['name']}) in {channel.mention}.")

    @g.command(name="remove-player", description="Stop posting this player's hatches")
    async def remove_player(i: discord.Interaction, roblox: str):
        n = db.x("DELETE FROM hatch_players WHERE guild_id=? AND (CAST(uid AS TEXT)=? OR lower(username)=lower(?))",
                 i.guild_id, roblox, roblox)
        await i.response.send_message("✅ Removed." if n else f"**{roblox}** isn't tracked here.", ephemeral=True)

    @remove_player.autocomplete("roblox")
    async def _ac_player(i: discord.Interaction, cur: str):
        rows = db.q("SELECT uid, username FROM hatch_players WHERE guild_id=?", i.guild_id)
        return [app_commands.Choice(name=r["username"], value=str(r["uid"]))
                for r in rows if cur.lower() in r["username"].lower()][:25]

    @g.command(name="list", description="What this server tracks, and who gets pinged")
    async def list_(i: discord.Interaction):
        clans = db.q("SELECT * FROM hatch_clans WHERE guild_id=?", i.guild_id)
        players = db.q("SELECT * FROM hatch_players WHERE guild_id=?", i.guild_id)
        links = db.q("SELECT * FROM links WHERE guild_id=? ORDER BY username", i.guild_id)
        lines = ["**🥚 Hatches on this server**"]
        lines += [f"🛡️ Clan **{c['clan_name']}** → <#{c['channel_id']}>" for c in clans]
        lines += [f"👤 Player **{p['username']}** → <#{p['channel_id']}>" for p in players]
        if not clans and not players:
            lines.append("Nothing yet. Start with `/hatches add-clan` or `/hatches add-player`.")
        if links:
            lines.append(f"\n**🔔 Pings** ({len(links)})")
            lines += [f"@{r['username']} → <@{r['user_id']}>" for r in links[:40]]
            if len(links) > 40:
                lines.append(f"…and {len(links) - 40} more")
        await i.response.send_message("\n".join(lines), ephemeral=True,
                                      allowed_mentions=discord.AllowedMentions.none())

    @g.command(name="test", description="Show the newest hatch from what this server tracks, right here")
    async def test(i: discord.Interaction):
        await i.response.defer()  # the answer (the picture) goes in this channel
        try:
            h, ch = await tracker.latest_for_guild(i.guild_id)
        except pu.SiteError as e:
            return await i.followup.send(f"petsuniverse.org didn't answer ({e}). Try again in a minute.")
        if not h:
            return await i.followup.send("No recent rare hatch found for what this server tracks. "
                                         "(Add a clan or player first, or try again after someone hatches.)")
        png = await card_png(h, tag="TEST · LATEST HATCH")
        note = f"🧪 Test post · the real ones go to <#{ch}>"
        if png:
            await i.followup.send(note, file=discord.File(io.BytesIO(png), "hatch.png"))
        else:
            await i.followup.send(note, embed=text_embed(h))
        db.log_post(i.guild_id, i.channel_id, "🧪 hatch test", f"{h.get('pretty') or h.get('pet')} by {h.get('display') or h.get('name')}", png)

    bot.tree.add_command(g)

    # ---------------------------------------------------------------- pings (everyone)
    @bot.tree.command(name="link", description="Get pinged when this Roblox account hatches something rare")
    @app_commands.describe(roblox="Your Roblox username (alts: run it once per account)",
                           user="Admins: link someone else")
    @app_commands.guild_only()
    async def link(i: discord.Interaction, roblox: str, user: discord.Member | None = None):
        target = user or i.user
        if target.id != i.user.id and not i.user.guild_permissions.manage_guild:
            return await i.response.send_message("Only admins (Manage Server) can link someone else.", ephemeral=True)
        await i.response.defer(ephemeral=True)
        try:
            u = await pu.roblox_user(roblox)
        except pu.SiteError as e:
            return await i.followup.send(str(e))
        if not u:
            return await i.followup.send(f"No Roblox user called **{roblox}**. Use the username, not the display name.")
        db.x("INSERT OR REPLACE INTO links VALUES (?,?,?,?)", i.guild_id, u["id"], u["name"], target.id)
        who = "You" if target.id == i.user.id else target.mention
        msg = f"✅ {who} will be pinged when **@{u['name']}** hatches something rare."
        tracked = any(int(p["uid"]) == u["id"] for p in db.q("SELECT uid FROM hatch_players WHERE guild_id=?", i.guild_id))
        if not tracked:
            for c in db.q("SELECT clan_id FROM hatch_clans WHERE guild_id=?", i.guild_id):
                ms, _ = await pu.clan_members(c["clan_id"])
                if any(int(m.get("u") or 0) == u["id"] for m in ms):
                    tracked = True
                    break
        if not tracked:
            msg += ("\n⚠️ This account isn't in a clan this server tracks (and isn't tracked as a player), "
                    "so its hatches aren't posted here yet. An admin can add it with `/hatches add-player`.")
        await i.followup.send(msg, allowed_mentions=discord.AllowedMentions.none())

    @bot.tree.command(name="unlink", description="Stop the pings for a Roblox account")
    @app_commands.describe(roblox="The Roblox username", user="Admins: unlink someone else")
    @app_commands.guild_only()
    async def unlink(i: discord.Interaction, roblox: str, user: discord.Member | None = None):
        target = user or i.user
        if target.id != i.user.id and not i.user.guild_permissions.manage_guild:
            return await i.response.send_message("Only admins (Manage Server) can unlink someone else.", ephemeral=True)
        n = db.x("DELETE FROM links WHERE guild_id=? AND user_id=? AND (CAST(uid AS TEXT)=? OR lower(username)=lower(?))",
                 i.guild_id, target.id, roblox, roblox)
        await i.response.send_message("✅ Unlinked." if n else f"**{roblox}** isn't linked to {target.mention}.",
                                      ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

    @unlink.autocomplete("roblox")
    async def _ac_link(i: discord.Interaction, cur: str):
        rows = db.q("SELECT uid, username FROM links WHERE guild_id=? AND user_id=?", i.guild_id, i.user.id)
        return [app_commands.Choice(name=r["username"], value=str(r["uid"]))
                for r in rows if cur.lower() in r["username"].lower()][:25]

    @bot.tree.command(name="links", description="Your linked Roblox accounts on this server")
    @app_commands.guild_only()
    async def links(i: discord.Interaction):
        rows = db.q("SELECT username FROM links WHERE guild_id=? AND user_id=?", i.guild_id, i.user.id)
        txt = ("**Your pings:** " + ", ".join(f"@{r['username']}" for r in rows)) if rows else \
            "You have no linked accounts here. Use `/link <roblox name>`."
        await i.response.send_message(txt, ephemeral=True)
