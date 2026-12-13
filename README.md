<p align="center">
  <img src="docs/images/banner.png" alt="PetUniverse Tracker, a Discord bot for Pets Universe on Roblox" width="100%">
</p>

<h1 align="center">PetUniverse Tracker</h1>

<p align="center">
  <b>The free Discord bot for <i>Pets Universe</i> on Roblox</b><br>
  Rare hatch tracker · clan war tracker · rubies tracker, posted as picture cards in your server
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white">
  <img alt="discord.py" src="https://img.shields.io/badge/discord.py-2.7-5865F2?logo=discord&logoColor=white">
  <img alt="Playwright" src="https://img.shields.io/badge/Playwright-cards-2EAD33?logo=playwright&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-WAL-003B57?logo=sqlite&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-f59e0b">
</p>

<p align="center">
  <a href="https://discord.com/oauth2/authorize?client_id=1577741851954520114">
    <img alt="Add to Discord" src="https://img.shields.io/badge/Add%20to%20your%20server-5865F2?style=for-the-badge&logo=discord&logoColor=white" height="44">
  </a>
  <a href="https://sadecebar.github.io/petuniverse-tracker/">
    <img alt="Website" src="https://img.shields.io/badge/Website-f2dc1f?style=for-the-badge&logoColor=black" height="44">
  </a>
</p>

> **Meet Buzz.** 🐝 Buzz is the bee on the logo. Buzz watches a Roblox pet game all day and all night. When someone in your clan hatches a one‑in‑a‑billion pet, the war ranking moves or the rubies pile up, Buzz draws a picture card and posts it in your Discord server, usually within a minute.

**PetUniverse Tracker** is a public Discord bot for the Roblox game *Pets Universe* (some people search for it as *Pet Universe*). Server admins set everything up with slash commands. There are no config files and no restarts. It's used by several Discord communities and runs 24/7 on a home PC.

## ➕ Add it to your server

1. **[Invite PetUniverse Tracker](https://discord.com/oauth2/authorize?client_id=1577741851954520114)** and pick your server. You need the **Manage Server** permission there.
2. Set up what you want, for example:
   - `/hatches add-clan clan:<your clan> channel:#hatches` for rare hatch alerts
   - `/war add clan:<your clan> channel:#clan-war` for hourly war cards
   - `/rubies add-clan clan:<your clan> channel:#rubies` for rubies pictures
3. Optional: `/timezone` so times and "today" match your server, and tell your members to `/link roblox:<their name>` to get pinged on their own hatches.

Every `test` command (`/war test`, `/rubies test`, `/hatches test`) shows a card right away, so you can see it working.

<sub>It's free. It runs on a home PC, so it can be offline now and then.</sub>

---

## ✨ What it does

### 🥚 Rare hatches, live
Add a whole clan or a single player. Every rare pet they hatch is posted as a card with its value, how many exist, the odds and the player's luck. Players can `/link` their Roblox account to get pinged on their own hatches. Nobody else is pinged.

<p align="center"><img src="docs/images/hatch-card.png" alt="Hatch card" width="80%"></p>

### ⚔️ Clan war, every hour
Each hour every clan gets one card: what each member earned in war points, the clan's total, and its place in the season (with ▲/▼ movement). Up to 5 clans per server. The bot reads the war's schedule from the site: at the end it posts a **final result** card, stays quiet during the break and starts again when the next war begins.

Right after it comes a **second picture**: the clan's earnings this hour, a graph of the last 24 hours against the clans next to it, hourly points, and who is closing in or pulling away. It starts with each war and grows to a full day. It is on by default; admins can turn it off with `/war trend off`.

<p align="center"><img src="docs/images/trend-card.png" alt="Clan trend card" width="90%"></p>

<p align="center"><img src="docs/images/war-card.png" alt="Clan war card" width="90%"></p>

### 💎 Rubies, per clan
Rubies earned per hour, rubies earned today and rubies donated to the clan today, for every member, plus the clan's donation total at the top. Each clan gets its own picture, posted every 1–24 hours.

<p align="center"><img src="docs/images/rubies-card.png" alt="Rubies card" width="90%"></p>

### 📈 Player stats, on demand
`/stats roblox:<name>` shows any player's stats from the Pets Universe site as one card: total value, unique hatched, currencies, breakables, fishing, global rankings and masteries. Leave the name empty to see your own account (after `/link`). Players who turned on *Private Player Stats* in the game stay hidden.

`/warhistory roblox:<name>` shows how a player placed in past clan wars: place among all players, place in their clan, points and how the clan finished. The site only shows the current war, so the bot saves the final standings of the top 50 clans when each war ends (from Clan War #3 on). Players outside those clans, or with 0 points in a war, aren't in it.

<p align="center"><img src="docs/images/warhistory-card.png" alt="War history card" width="60%"></p>

<p align="center"><img src="docs/images/stats-card.png" alt="Player stats card" width="90%"></p>

### 📊 A dashboard for the owner
A local web page (bound to `127.0.0.1` only) shows whether the bot is healthy. It lists every server, what the bot posted and which commands were used in the last 12 hours (with the pictures), and how much CPU, RAM, disk and network the bot uses.

<p align="center"><img src="docs/images/dashboard.png" alt="Dashboard" width="75%"></p>

<sub>All players, clans and servers in these pictures are made up. Only the pet on the hatch card is real.</sub>

---

## ⌨️ Commands

| Command | Who | What it does |
|---|---|---|
| `/hatches add-clan` · `add-player` | admins | Post rare hatches from a clan or one player in a channel |
| `/hatches remove-clan` · `remove-player` · `list` · `test` | admins | Manage the hatch tracker |
| `/link roblox:<name>` · `/unlink` · `/links` | everyone | Get pinged when your own account hatches something rare |
| `/war add` · `remove` · `list` · `test` | admins | Hourly war cards for up to 5 clans |
| `/war trend on` · `off` | admins | The second picture after each hourly card (last 24 h graph), on by default |
| `/rubies add-clan` · `add-player` · `remove` · `every` · `stop` · `test` | admins | Rubies pictures, every 1–24 h |
| `/stats roblox:<name>` | everyone | A player's stats as one card |
| `/warhistory roblox:<name>` | everyone | How a player placed in past clan wars (saved when each war ends) |
| `/clanhour clan:<name or tag>` | everyone | What each member of a top 10 clan earned in the last hour (only when asked, nothing is posted by itself) |
| `/timezone` | admins | Show times in the server's own time zone |
| `/status` | admins | What is tracked here, and when it last ran |

Admin commands need the **Manage Server** permission. Every `test` command posts the card right where you type it.

---

## 🛠️ How it works

```mermaid
flowchart LR
    site[(petsuniverse.org<br/>public API)] -->|one shared poller<br/>rate limited| bot
    roblox[(Roblox APIs<br/>usernames, avatars)] --> bot
    subgraph bot [PetUniverse Tracker]
        direction TB
        loops[hatch loop · every minute<br/>war loop · every hour<br/>rubies loop · every hour] --> db[(SQLite)]
        loops --> cards[HTML card → PNG<br/>headless Chrome]
    end
    cards -->|picture posts| discord[Discord servers]
    discord -->|slash commands| bot
    bot --> dash[Local dashboard<br/>127.0.0.1:8787]
```

**Some of the design decisions:**

- **One read for every server.** The hatch feed is read once a minute and matched against all tracked clans and players in every server, so adding servers doesn't add load on the site.
- **Polite to the source.** All site requests go through one queue with a gap between them. "Too many requests" and server errors are retried with a backoff.
- **Survives a flaky source.** The site sometimes shows an empty member list for an hour. The last good list is kept in memory *and* in the database, so a restart during a gap doesn't lose it. The war tracker says "website issue" instead of posting an empty card.
- **Knows the war schedule.** Start and end times come from the site, so the bot posts a final card at the end, stays quiet between wars and never compares one war's points with the next one's.
- **Cards are real HTML.** Each card is an HTML/CSS template drawn to a PNG by a shared headless Chrome (Playwright). The pictures are sent as plain attachments so Discord shows them large.
- **Safe by default.** The token is read from a git‑ignored `.env`. Commands are limited to admins where it matters. Pings only go to people who linked themselves (or were linked by an admin). The dashboard is reachable from the same machine only.
- **Cheap on Discord.** Slash commands are only re‑synced when their definitions actually change (a hash of the command tree is stored).

---

## 🚀 Run it yourself

1. **Create a Discord application** at the [Developer Portal](https://discord.com/developers/applications), add a bot and copy its token. No privileged intents are needed.
2. **Install** (Python 3.11+ and Google Chrome are needed; Chrome draws the cards):
   ```bash
   git clone https://github.com/sadecebar/petuniverse-tracker.git
   cd petuniverse-tracker
   python -m venv .venv
   .venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
   pip install -r requirements.txt
   ```
3. **Add your token:** copy `.env.example` to `.env` and fill in `DISCORD_TOKEN`.
4. **Start:**
   ```bash
   python bot.py
   ```
   The dashboard is at http://localhost:8787. On Windows, `start-hidden.vbs` runs the bot in the background and restarts it if it stops.

| Setting (environment / `.env`) | Default | |
|---|---|---|
| `DISCORD_TOKEN` | – | The bot's token (required) |
| `DEV_GUILD_ID` | – | A test server where commands show up instantly |
| `PUT_DATA` | `%LOCALAPPDATA%\PetUniverseTracker\data` | Where the database, log and picture copies go |
| `DASHBOARD_PORT` | `8787` | Port of the local dashboard |
| `DASHBOARD_HOST` | `127.0.0.1` | Address of the dashboard (`0.0.0.0` inside Docker, where the port is published on the host's `127.0.0.1` only) |

### 🐳 On a server (Docker)

The same bot runs in a container (`Dockerfile`, `docker-compose.yml`). A push to `main` runs the checks, builds the image, publishes it to GHCR and, once a server is set up, deploys it there (`.github/workflows/ci-deploy.yml`).

| Step | |
|---|---|
| Check | `compileall`, `ruff` (syntax and undefined names), and an import smoke test with no token |
| Image | Python 3.11 + Chromium, runs as a non-root user, health check on `/healthz` (200 once connected to Discord) |
| Deploy | SSH to the server with a key that only does that, pinned host key, `docker compose pull && up -d`, then waits for the health check |
| State | The database, log and picture copies live in the `bot-data` volume and survive updates |
| Backup | `deploy/backup.sh` (daily, SQLite online backup, 14 days kept) |

**Set up a server** (any Debian/Ubuntu VPS with 2 GB RAM or more): run `deploy/setup-vps.sh` on it once. It installs Docker, creates a `deploy` user with your SSH key, turns off password login, opens only SSH, and adds fail2ban, automatic security updates and swap. Then add these to the GitHub repository (Settings → Secrets and variables → Actions):

| Name | Kind | Value |
|---|---|---|
| `VPS_HOST` | secret | The server's address |
| `VPS_USER` | secret | `deploy` |
| `VPS_SSH_KEY` | secret | The private key that matches the public key you gave the script |
| `VPS_HOST_KEY` | secret | The server's host key, from `ssh-keyscan -t ed25519 <server>` (the part after the address) |
| `DEPLOY_ENABLED` | variable | `true`, once everything above is ready (until then the deploy job is skipped) |

Make the package public once (GitHub → your profile → Packages → the image → Package settings → Change visibility), so the server can pull it without a login. The image holds only this public code; the token is never in it.

**Moving from a PC.** Only one copy may run at a time, or both answer every command.
1. Put `.env` (with `DISCORD_TOKEN`) on the server: `scp .env deploy@<server>:/opt/petuniverse/.env` and `chmod 600` it.
2. Check the server can reach the site: `curl -s -o /dev/null -w "%{http_code}
" "https://petsuniverse.org/api/public.php?r=meta"` should print `200`. (Some sites block data-centre addresses.)
3. **Stop the bot on the PC**, then copy its database: `scp bot.sqlite3 deploy@<server>:/tmp/`.
4. On the server:
   ```bash
   cd /opt/petuniverse
   docker compose up --no-start
   docker compose run --rm --no-deps --user root -v /tmp/bot.sqlite3:/in/bot.sqlite3:ro bot      sh -c 'cp /in/bot.sqlite3 /data/bot.sqlite3 && chown 10001:10001 /data/bot.sqlite3'
   docker compose up -d
   ```
5. Watch `docker inspect --format '{{.State.Health.Status}}' petuniverse-bot` turn `healthy`. The dashboard is on the server's own port 8787: `ssh -L 8787:localhost:8787 deploy@<server>`, then open http://localhost:8787.

---

## 📁 Project layout

| File | |
|---|---|
| `bot.py` | Starts everything: Discord client, command sync, `/status`, `/timezone`, logging |
| `hatches.py` · `hatchcard.py` | Hatch feed, matching, pings, `/hatches` and `/link` · the hatch card |
| `war.py` · `clancard.py` | Hourly war snapshots, war schedule, final cards, `/war` · the war card style |
| `rubies.py` · `rubycard.py` | Hourly player and donation snapshots, `/rubies` · the rubies card style |
| `rubyplayer.py` | The full rubies card for a single tracked player (place, rates, last 24 hours, players around them) |
| `warhistory.py` · `warhistcard.py` | Saves the final standings of the top 50 clans when a war ends, `/warhistory` · its card |
| `tophour.py` | Keeps the two newest readings of the top 10 clans, `/clanhour` |
| `stats.py` · `statscard.py` · `statdata.py` | `/stats` · the stats card · the site's stat labels and icons |
| `pu.py` | Everything that talks to petsuniverse.org and Roblox: one request queue, caches |
| `render.py` | HTML → PNG with one shared headless Chrome |
| `db.py` | SQLite (WAL) tables, a small key‑value store, the 12‑hour post and command log |
| `dashboard.py` | The local status page |
| `Dockerfile` · `docker-compose.yml` · `deploy/` | The container, the server setup script and the daily backup |
| `.github/workflows/ci-deploy.yml` | Checks, image build, GHCR push and deploy |
| `config.py` | Paths and settings |

---

<sub>A fan project. Not affiliated with Roblox or the makers of Pets Universe. Game data comes from the public petsuniverse.org site; please keep its request limits in mind if you run your own copy.</sub>
