#!/usr/bin/env bash
# Ubuntu installer. Run as the account that will operate the classroom.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/classroom"
die() { printf 'BETT: %s\n' "$*" >&2; exit 1; }
usage() {
  echo 'Usage: ./install-bett.sh [--intranet INTERFACE PRIVATE_IPV4_CIDR | --prepare-only]'
  echo 'Default: install and start locally. --intranet also enables both services at boot.'
  echo '--prepare-only installs dependencies and configuration without launching the classroom.'
}
mode=local
case "${1:-}" in
  --help|-h) usage; exit 0 ;;
  --prepare-only) mode=prepare; shift ;;
  --intranet)
    [[ $# == 3 ]] || { usage; exit 2; }
    mode=lan; interface=$2; network=$3; shift 3 ;;
esac
[[ $# == 0 ]] || { usage; exit 2; }
(( EUID != 0 )) || die 'Run as the demo user, without sudo.'
[[ -f /etc/os-release ]] || die 'Ubuntu required.'
( . /etc/os-release; [[ $ID == ubuntu ]] ) || die 'This installer targets Ubuntu.'
if [[ $mode == lan ]]; then
  systemctl --user show --property=Version >/dev/null || die 'Sign in to a systemd user session.'
fi
mkdir -p .bett
missing=()
for pkg in ca-certificates curl iproute2 python3-venv libespeak-ng1 psmisc zstd xdg-utils; do
  if [[ $(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true) != 'install ok installed' ]]; then
    missing+=("$pkg")
  fi
done
if (( ${#missing[@]} )); then
  sudo apt-get update
  sudo apt-get install -y "${missing[@]}"
fi

if [[ ! -e .venv ]]; then
  if command -v python3.11 >/dev/null && python3.11 -c 'import ensurepip, venv' 2>/dev/null; then
    python3.11 -m venv .venv
  else
    if command -v uv >/dev/null; then
      uv_bin=$(command -v uv)
    else
      uv_bin=.bett/bootstrap/bin/uv
      if [[ ! -x $uv_bin ]]; then
        python3 -m venv .bett/bootstrap
        .bett/bootstrap/bin/python -m pip install uv
      fi
    fi
    "$uv_bin" venv --python 3.11 --seed .venv
  fi
fi
py=.venv/bin/python
"$py" -c 'import pip, sys; assert sys.version_info[:2] == (3,11) and sys.prefix != sys.base_prefix' ||
  die 'Existing classroom/.venv needs Python 3.11 and pip. See INSTALL.md.'
"$py" -m pip install -r requirements.txt
if [[ ! -e .env ]]; then
  (umask 077; set -C; sed 's|^PUBLIC_URL=.*|PUBLIC_URL=http://127.0.0.1:8001|' .env.ollama.example > .env)
fi
"$py" - <<'PY'
from app import config as c
if (c.TUTOR_BASE_URL != "http://127.0.0.1:11434/v1" or c.GRADER_BASE_URL != c.TUTOR_BASE_URL
        or c.TUTOR_MODEL != "qwen2.5vl:7b" or c.GRADER_MODEL != c.TUTOR_MODEL
        or c.PUBLIC_URL != "http://127.0.0.1:8001"):
    raise SystemExit("Existing .env or exported values differ from local defaults. Review INSTALL.md.")
PY

if ! command -v ollama >/dev/null; then
  echo 'Ollama is missing. Its official Linux installer will make system-wide changes.'
  read -r -p 'Run https://ollama.com/install.sh with administrator privileges? [y/N] ' answer || answer=n
  [[ $answer == y || $answer == Y ]] || die 'Install Ollama manually and rerun.'
  curl -fsSL --retry 2 https://ollama.com/install.sh -o .bett/ollama-install.sh
  sh .bett/ollama-install.sh
fi
export OLLAMA_HOST=http://127.0.0.1:11434
ready() { curl --noproxy '*' -fsS --max-time 3 "$OLLAMA_HOST/api/tags" >/dev/null 2>&1; }
if [[ $mode == lan ]]; then
  "$py" deploy/intranet.py "$interface" "$network" --check
  if ! systemctl is-enabled --quiet ollama; then
    sudo systemctl enable ollama
  fi
fi
if ! ready; then
  sudo systemctl start ollama
  for i in {1..30}; do ready && break; sleep 1; done
  ready || die 'Ollama did not start. Inspect journalctl -u ollama -b.'
fi
ollama show qwen2.5vl:7b >/dev/null 2>&1 || ollama pull qwen2.5vl:7b
./setup-voice.sh
"$py" -m pip check
"$py" -c 'from app.main import app; from app.maths import check; assert check("2x=8", ["x=4"]).correct'
if [[ $mode == prepare ]]; then
  echo 'Prepared. No classroom started.'
  exit 0
fi
classroom_ready() {
  curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8001/api/info 2>/dev/null | grep -q '"grader_model"'
}
if [[ $mode == lan ]]; then
  ./deploy/install-intranet.sh "$interface" "$network"
  if classroom_ready && ! systemctl --user is-active --quiet bett-classroom; then
    echo 'Manual classroom detected. Leave it running and reboot after the session to activate both services.'
    exit 0
  fi
  # Apply a changed interface without restarting the classroom worker.
  systemctl --user restart bett-intranet
  for i in {1..30}; do classroom_ready && break; sleep 1; done
  classroom_ready || die 'Check journalctl --user -u bett-classroom -b.'
  ip_url=$("$py" deploy/intranet.py "$interface" "$network" --check)
  curl --noproxy '*' -fsS --retry 5 --retry-connrefused --max-time 5 "${ip_url#Student URL: }" >/dev/null ||
    die 'Check journalctl --user -u bett-intranet -b.'
elif systemctl --user is-enabled --quiet bett-classroom 2>/dev/null; then
  if ! classroom_ready; then systemctl --user start bett-classroom; fi
  for i in {1..30}; do classroom_ready && break; sleep 1; done
  classroom_ready || die 'Check journalctl --user -u bett-classroom -b.'
else
  ../launch-bett.sh --check
fi
echo 'Teacher: http://127.0.0.1:8001/teacher'
echo 'Student: http://127.0.0.1:8001/m'
echo 'Run ./launch-bett.sh --preflight from the repository root to check camera availability.'
