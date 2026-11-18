#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script with sudo: sudo bash deploy/oracle-cloud/install.sh" >&2
  exit 1
fi

APP_ROOT="/opt/botsy-discord-bot"
REPO_URL="https://github.com/botsystudios/discord-bot.git"
SERVICE_USER="botsybot"

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y git python3 python3-venv

if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$APP_ROOT" --create-home --shell /usr/sbin/nologin "$SERVICE_USER"
fi

install -d -o "$SERVICE_USER" -g "$SERVICE_USER" "$APP_ROOT"
if git -C "$APP_ROOT/app" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  git -C "$APP_ROOT/app" pull --ff-only
elif [[ -e "$APP_ROOT/app" ]]; then
  echo "$APP_ROOT/app exists but is not a Git checkout. Move it aside before installing." >&2
  exit 1
else
  git clone --depth 1 "$REPO_URL" "$APP_ROOT/app"
fi

chown -R "$SERVICE_USER:$SERVICE_USER" "$APP_ROOT"
runuser -u "$SERVICE_USER" -- python3 -m venv "$APP_ROOT/venv"
runuser -u "$SERVICE_USER" -- "$APP_ROOT/venv/bin/python" -m pip install --no-cache-dir -r "$APP_ROOT/app/requirements.txt"

install -m 0644 "$APP_ROOT/app/deploy/oracle-cloud/botsy-discord-bot.service" /etc/systemd/system/botsy-discord-bot.service
systemctl daemon-reload

echo
echo "Bot files and service are installed."
echo "Next, add DISCORD_TOKEN to /etc/botsy-discord-bot.env, then run:"
echo "  sudo systemctl enable --now botsy-discord-bot"
echo "See deploy/oracle-cloud/README.md in the repository for full steps."
