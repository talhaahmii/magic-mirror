#!/bin/sh
set -eu

VENV=/var/lib/magic-mirror/voice-venv
REQ=/usr/share/magic-mirror/voice-requirements.txt
COMPLETE=/var/lib/magic-mirror/voice-setup-complete

if [ -e "$COMPLETE" ]; then
    exit 0
fi

if [ "$(id -u)" -ne 0 ]; then
    echo "Run this command as root." >&2
    exit 1
fi

mkdir -p /var/lib/magic-mirror
python3 -m venv --system-site-packages "$VENV"
"$VENV/bin/pip" install --requirement "$REQ"
"$VENV/bin/pip" install --no-deps openwakeword==0.6.0
"$VENV/bin/python" -c "import vosk; import webrtcvad"
"$VENV/bin/python" -c \
    "from openwakeword.utils import download_models; download_models(model_names=['hey_jarvis_v0.1'])"

chown -R weston:audio /var/lib/magic-mirror
touch "$COMPLETE"

printf '%s\n' "Voice dependencies installed. Add the Gemini API key to /var/lib/magic-mirror/gemini-api-key for conversational responses."
