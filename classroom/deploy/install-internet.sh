#!/usr/bin/env bash
# A dedicated, remotely managed named tunnel. Never accept credentials as arguments.
set -euo pipefail
umask 077
cd "$(dirname "$(realpath "$0")")/.."
check=0
if [[ ${1:-} == --check ]]; then check=1; shift; fi
if [[ $# != 1 || $EUID == 0 ]]; then
  echo "Usage as the demo user: $0 [--check] classroom.example.org" >&2
  exit 2
fi
host=$1
py=.venv/bin/python
config=$HOME/.config/bett-classroom
"$py" -c 'from deploy.internet import hostname; import sys; hostname(sys.argv[1])' "$host"
if (( ! check )); then "$py" -m deploy.internet "$host" --init; fi
if ! systemctl --user is-enabled --quiet bett-classroom; then
  echo 'Enable the managed classroom using install-bett.sh --intranet first.' >&2
  exit 1
fi
if [[ $(loginctl show-user "$USER" -p Linger --value) != yes ]]; then
  echo 'Enable user lingering for startup before login.' >&2
  exit 1
fi
mkdir -p .bett/bin
if [[ ! -x .bett/bin/cloudflared || ${UPDATE_CLOUDFLARED:-0} == 1 ]]; then
  "$py" - <<'PY'
import hashlib, json, os, pathlib, platform, urllib.request
arch = {"aarch64":"arm64", "x86_64":"amd64"}[platform.machine()]
name = "cloudflared-linux-" + arch
with urllib.request.urlopen("https://api.github.com/repos/cloudflare/cloudflared/releases/latest", timeout=30) as response:
    asset = next(a for a in json.load(response)["assets"] if a["name"] == name)
url = asset["browser_download_url"]
if not url.startswith("https://github.com/cloudflare/cloudflared/releases/download/"):
    raise SystemExit("Unexpected cloudflared release URL")
with urllib.request.urlopen(url, timeout=180) as response:
    data = response.read()
if "sha256:" + hashlib.sha256(data).hexdigest() != asset.get("digest"):
    raise SystemExit("Missing or mismatched cloudflared release checksum")
path = pathlib.Path(".bett/bin/cloudflared.part")
path.write_bytes(data)
path.chmod(0o700)
os.replace(path, ".bett/bin/cloudflared")
PY
fi
.bett/bin/cloudflared --version
if [[ $check == 0 && ! -s $config/tunnel-token ]]; then
  echo 'Use a dedicated tunnel. Route the public hostname only to http://127.0.0.1:8010.'
  read -rsp "Paste the tunnel token here (input hidden): " token
  echo
  [[ $token =~ ^[a-zA-Z0-9_+/=-]{60,}$ ]] || { echo 'Invalid token format.' >&2; exit 1; }
  (set -C; printf '%s' "$token" > "$config/tunnel-token")
  unset token
fi
if (( ! check )); then
  "$py" -c 'from deploy.internet import CONFIG, private_file; private_file(CONFIG / "tunnel-token")'
fi
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$units"
root=${PWD//%/%%}
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/bett-{internet,tunnel}.service; rmdir "$tmp"' EXIT
cat > "$tmp/bett-internet.service" <<EOF
[Unit]
Description=BETT authenticated Internet gateway
After=bett-classroom.service
StartLimitIntervalSec=0

[Service]
WorkingDirectory=$root
ExecStart=/usr/bin/env .venv/bin/python -m deploy.internet $host
Restart=on-failure
RestartSec=10
NoNewPrivileges=true
UMask=0077

[Install]
WantedBy=default.target
EOF
cat > "$tmp/bett-tunnel.service" <<EOF
[Unit]
Description=BETT Cloudflare Tunnel
Requires=bett-internet.service
After=bett-internet.service
PartOf=bett-internet.service
StartLimitIntervalSec=0

[Service]
WorkingDirectory=$root
ExecStart=/usr/bin/env .bett/bin/cloudflared tunnel --no-autoupdate run --token-file %h/.config/bett-classroom/tunnel-token
Restart=on-failure
RestartSec=10
NoNewPrivileges=true
UMask=0077

[Install]
WantedBy=default.target
EOF
systemd-analyze --user verify "$tmp"/*.service
if (( check )); then
  echo 'Gateway prerequisites and service definitions verified. No tunnel started.'
  exit 0
fi
install -m 600 "$tmp"/*.service "$units/"
systemctl --user daemon-reload
systemctl --user enable bett-internet bett-tunnel
systemctl --user restart bett-internet
for i in {1..20}; do
  if curl -fsS --noproxy '*' --max-time 2 -H "Host: $host" -H "X-Forwarded-Proto: https" \
    -H "CF-Connecting-IP: 192.0.2.1" http://127.0.0.1:8010/m 2>/dev/null | grep -q 'Join the classroom'; then
    systemctl --user is-active --quiet bett-internet
    systemctl --user restart bett-tunnel
    echo "Connector started. Verify https://$host/m and https://$host/teacher from a separate network."
    exit 0
  fi
  sleep 1
done
echo 'Gateway unavailable. Check journalctl --user -u bett-internet.' >&2
exit 1
