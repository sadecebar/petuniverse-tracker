#!/usr/bin/env bash
# One-time setup of a fresh Debian 12/13 or Ubuntu 22.04+ server for the bot. Run as root:
#   bash setup-vps.sh "ssh-ed25519 AAAA... your-public-key"
# Read it before you run it. It:
#   - installs Docker (Docker's official install script)
#   - makes a "deploy" user that GitHub Actions (and you) log in as, with your public key
#   - turns off SSH password login and root login, opens only SSH in the firewall, adds fail2ban
#   - installs automatic security updates, and a 2 GB swap file if the server has none (Chrome peaks)
#   - sets up /opt/petuniverse and a daily database backup
set -euo pipefail

PUBKEY="${1:-}"
[ "$(id -u)" = 0 ] || { echo "Run as root."; exit 1; }
case "$PUBKEY" in ssh-*|ecdsa-*|sk-*) ;; *) echo 'Usage: bash setup-vps.sh "<your SSH public key>"'; exit 1;; esac

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl ufw fail2ban unattended-upgrades cron

# Docker (also installs the compose plugin)
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
systemctl enable --now docker

# The user that deploys. Being in the docker group is root-equivalent on this box, which is fine for a
# server that only runs this bot; its key is the one secret GitHub holds.
id deploy >/dev/null 2>&1 || useradd --create-home --shell /bin/bash deploy
usermod -aG docker deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
grep -qxF "$PUBKEY" /home/deploy/.ssh/authorized_keys 2>/dev/null || echo "$PUBKEY" >> /home/deploy/.ssh/authorized_keys
chown deploy:deploy /home/deploy/.ssh/authorized_keys && chmod 600 /home/deploy/.ssh/authorized_keys

# SSH: keys only, no root login (the deploy key works first, so you can't lock yourself out)
cat > /etc/ssh/sshd_config.d/99-hardening.conf <<'CONF'
PasswordAuthentication no
PermitRootLogin no
KbdInteractiveAuthentication no
CONF
systemctl reload ssh 2>/dev/null || systemctl reload sshd

# Firewall: the bot only makes outgoing connections, so only SSH is open
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw --force enable
systemctl enable --now fail2ban

# Automatic security updates
echo 'APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";' > /etc/apt/apt.conf.d/20auto-upgrades

# Swap, so a Chrome spike can't get the bot killed
if [ -z "$(swapon --show --noheadings)" ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# App folder and the daily backup
install -d -o deploy -g deploy /opt/petuniverse /opt/petuniverse/backups
install -m 755 "$(dirname "$0")/backup.sh" /opt/petuniverse/backup.sh
echo '15 4 * * * deploy /opt/petuniverse/backup.sh >> /opt/petuniverse/backups/backup.log 2>&1' > /etc/cron.d/petuniverse-backup

cat <<'MSG'

Server ready. Next:
  1. Copy the bot's token file:   scp .env deploy@<server>:/opt/petuniverse/.env      (chmod 600 it)
  2. Copy the database over (see "Moving from a PC" in the README), then push to main: GitHub does the rest.
  3. Pin the host key for GitHub:  ssh-keyscan -t ed25519 <server>   -> the secret VPS_HOST_KEY (the part after the host name)
MSG
