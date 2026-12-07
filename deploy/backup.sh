#!/usr/bin/env bash
# Daily safe copy of the bot's database (SQLite's online backup, fine while the bot runs).
# Keeps 14 days in /opt/petuniverse/backups. Copy that folder somewhere off the server too.
set -euo pipefail
cd /opt/petuniverse
name="bot-$(date -u +%Y%m%d-%H%M).sqlite3"
docker exec petuniverse-bot python -c "
import sqlite3, sys
src = sqlite3.connect('/data/bot.sqlite3')
dst = sqlite3.connect('/tmp/backup.sqlite3')
with dst:
    src.backup(dst)
dst.close(); src.close()
"
docker cp petuniverse-bot:/tmp/backup.sqlite3 "backups/$name"
docker exec petuniverse-bot rm -f /tmp/backup.sqlite3
gzip -f "backups/$name"
find backups -name 'bot-*.sqlite3.gz' -mtime +14 -delete
echo "$(date -u +%FT%TZ) backup ok: backups/$name.gz"
