#!/usr/bin/env bash
set -eu
cd "$(dirname "$(realpath "$0")")"
base=http://127.0.0.1:8001
ready() { curl -fsS --max-time 2 "$base/api/info" 2>/dev/null | grep -q '"grader_model"'; }
fail() {
  printf '%s\n' "$1" >&2
  if [[ -n "${DISPLAY:-}" ]] && command -v zenity >/dev/null; then zenity --error --title="BETT Classroom" --text="$1"; fi
  exit 1
}
# Diagnostic only. Never open the camera, start services or stop other demos.
if [[ "${1:-}" == "--preflight" ]]; then
  problems=0
  warn() { printf 'CHECK  %s\n' "$1"; problems=1; }
  if curl -fsS --max-time 3 http://127.0.0.1:11434/api/tags 2>/dev/null |
     classroom/.venv/bin/python -c 'import json,sys;sys.exit(not any(m["name"]=="qwen2.5vl:7b" for m in json.load(sys.stdin)["models"]))' 2>/dev/null; then
    echo "OK     Local Ollama lists qwen2.5vl:7b."
  else
    warn "Check local Ollama, qwen2.5vl:7b and the classroom Python environment."
  fi
  if (cd classroom && .venv/bin/python -c 'from app.main import app; from app.maths import check; assert check("2x=8",["x=4"]).correct') 2>/dev/null; then
    echo "OK     Classroom imports and SymPy equation check."
  else
    warn "Check classroom/.venv and requirements.txt."
  fi
  if (cd classroom && .venv/bin/python -m app.voice); then
    echo "OK     The British English voice generated audio. Use Listen to check the speaker."
  else
    warn "Check the British English voice and run classroom/setup-voice.sh before the show."
  fi
  found=0
  for device in /dev/video[0-9]*; do
    [[ -c "$device" ]] || continue
    found=1
    if [[ ! -r "$device" || ! -w "$device" ]]; then
      warn "$device access is restricted."
    elif ! command -v fuser >/dev/null; then
      warn "$device detected. Install psmisc to check for other users."
    elif pids=$(fuser "$device" 2>/dev/null); then
      warn "$device is open (PID $pids). Check camera tabs or other demos before retrying."
    else
      echo "INFO   $device detected. No visible holder. Confirm the preview in Camera."
    fi
  done
  if (( !found )); then warn "No video device visible. Check USB and device access."; fi
  if ready; then echo "OK     Classroom is running."
  else echo "INFO   Classroom is not responding yet. Launch it after the checks."; fi
  exit "$problems"
fi
if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  fail "Ollama is unavailable. Start the local Ollama service and try again."
fi
ollama show qwen2.5vl:7b >/dev/null 2>&1 || fail "The local qwen2.5vl:7b model is missing."
if ! ready; then
  mkdir -p classroom/.bett
  nohup ./start-classroom.sh >classroom/.bett/server.log 2>&1 </dev/null &
  server_pid=$!
  for n in {1..48}; do
    sleep .25
    if ready; then break; fi
  done
  ready || fail "The classroom could not start. Check port 8001 and classroom/.bett/server.log."
fi
if [[ "${1:-}" == "--check" ]]; then
  curl -fsS "$base/api/info"
  exit 0
fi
if [[ "${1:-}" != "--serve" ]]; then xdg-open "$base/teacher"; fi
if [[ -n "${server_pid:-}" ]]; then wait "$server_pid"; fi
