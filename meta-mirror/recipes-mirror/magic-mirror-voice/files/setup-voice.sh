#!/bin/sh
set -eu

VENV=/var/lib/magic-mirror/voice-venv
REQ=/usr/share/magic-mirror/voice-requirements.txt

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this command as root." >&2
    exit 1
fi

mkdir -p /var/lib/magic-mirror
python3 -m venv "$VENV"
"$VENV/bin/pip" install --upgrade pip
"$VENV/bin/pip" install --requirement "$REQ"
chown -R weston:audio /var/lib/magic-mirror
systemctl restart magic-mirror-voice.service

printf '%s\n' "Voice dependencies installed. Add Google Assistant credentials and edit /etc/magic-mirror/voice.json."
