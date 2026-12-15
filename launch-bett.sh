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
