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
"$VENV/bin/pip" install --requirement "$REQ"
"$VENV/bin/pip" install --no-deps openwakeword==0.6.0
"$VENV/bin/python" -c \
    "from openwakeword.utils import download_models; download_models(model_names=['hey_jarvis_v0.1'])"

MODEL=/var/lib/magic-mirror/vosk-model-small-en-us-0.15
if [ ! -d "$MODEL" ]; then
    MODEL_ARCHIVE=/var/lib/magic-mirror/vosk-model-small-en-us-0.15.zip
    python3 - "$MODEL_ARCHIVE" <<'PY'
import sys
import urllib.request

urllib.request.urlretrieve(
    "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
    sys.argv[1],
)
PY
    python3 - "$MODEL_ARCHIVE" /var/lib/magic-mirror <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as archive:
    archive.extractall(sys.argv[2])
PY
    rm -f "$MODEL_ARCHIVE"
fi

chown -R weston:audio /var/lib/magic-mirror
systemctl restart magic-mirror-voice.service

printf '%s\n' "Voice dependencies installed. Add the Gemini API key to /var/lib/magic-mirror/gemini-api-key for conversational responses."
