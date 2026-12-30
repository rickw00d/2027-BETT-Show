#!/usr/bin/env bash
# GB10 exhibition host. Keep active sessions and public access settings intact.
set -euo pipefail
units=(bett-fast-tutor bett-classroom bett-intranet bett-hotspot)
mode=${1:---check}
case "$mode" in
  --check|--enable|--start) ;;
  *) echo 'Usage: ./boot-bett.sh [--check|--enable|--start]' >&2; exit 2 ;;
esac
if (( EUID == 0 )); then echo 'Run as the exhibition desktop user.' >&2; exit 1; fi
user=$(id -un)
for unit in "${units[@]}"; do
  systemctl --user cat "$unit.service" >/dev/null
done
if [[ $mode == --enable ]]; then
  systemctl is-enabled --quiet ollama || { echo 'Enable ollama.service first.' >&2; exit 1; }
  loginctl enable-linger "$user"
  systemctl --user enable "${units[@]}"
elif [[ $mode == --start ]]; then
  systemctl is-active --quiet ollama || { echo 'Start ollama.service first.' >&2; exit 1; }
  systemctl --user start "${units[@]}"
fi
rc=0
check() {
  local label=$1
  shift
  if "$@" >/dev/null; then echo "OK     $label"; else echo "CHECK  $label"; rc=1; fi
}
check 'Start before login' test "$(loginctl show-user "$user" -p Linger --value)" = yes
for unit in ollama "${units[@]}"; do
  ctl=(systemctl)
  if [[ $unit != ollama ]]; then ctl+=(--user); fi
  check "$unit enabled" "${ctl[@]}" is-enabled --quiet "$unit.service"
  if [[ $mode != --enable ]]; then
    check "$unit active" "${ctl[@]}" is-active --quiet "$unit.service"
  fi
done
if [[ $mode != --enable ]]; then
  probe() { curl --noproxy '*' -fsS --max-time 5 "http://127.0.0.1:$1"; }
  check 'Tutor health' probe 18181/health
  check 'Classroom API' probe 8001/api/info
  check 'Ollama API' probe 11434/api/tags
fi
exit "$rc"
