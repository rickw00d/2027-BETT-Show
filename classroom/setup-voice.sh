#!/usr/bin/env bash
# One-time online setup. The classroom never downloads voices at runtime.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
.venv/bin/python -m pip --no-cache-dir install -r requirements-voice.txt
mkdir -p .bett/voice
cd .bett/voice
base=https://huggingface.co/rhasspy/piper-voices/resolve/main
fetch_voice() {
  local file="$1" hash="$2"
  if printf '%s  %s\n' "$hash" "$file" | sha256sum -c --status 2>/dev/null; then return; fi
  curl -fsSL --retry 2 --max-time 180 "$base/$remote" -o "$file.part"
  printf '%s  %s\n' "$hash" "$file.part" | sha256sum -c -
  mv "$file.part" "$file"
}
while read -r digest remote; do
  fetch_voice "${remote##*/}" "$digest"
done < ../../voice-models.sha256
cd ../..
.venv/bin/python -m app.voice
