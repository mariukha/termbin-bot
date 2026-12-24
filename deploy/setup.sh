#!/bin/bash
# Installs the bot as a systemd service on Debian or Ubuntu.
# Run it from a clone of the repository in /opt/termbin-bot.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ "$PWD" != /opt/termbin-bot ]; then
  echo "Clone the repository to /opt/termbin-bot first." >&2
  exit 1
fi

sudo apt-get update
sudo apt-get install -y python3-venv ffmpeg \
  tesseract-ocr tesseract-ocr-eng tesseract-ocr-ukr tesseract-ocr-pol tesseract-ocr-rus tesseract-ocr-deu

python3 -m venv venv
venv/bin/pip install -r requirements.txt

id termbin-bot >/dev/null 2>&1 || sudo useradd --system --no-create-home termbin-bot
[ -f .env ] || cp .env.example .env
sudo chown root:termbin-bot .env
sudo chmod 640 .env

sudo cp deploy/termbin-bot.service /etc/systemd/system/
sudo systemctl daemon-reload

echo "Put your tokens in /opt/termbin-bot/.env, then run:"
echo "  sudo systemctl enable --now termbin-bot"
