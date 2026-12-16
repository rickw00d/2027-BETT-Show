#!/usr/bin/env bash
# Install for the current user. Leave live sessions alone until the next boot.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
if [[ $# != 2 || ! $1 =~ ^[a-zA-Z0-9_.-]+$ || ! $2 =~ ^[0-9.]+/[0-9]+$ ]]; then
    echo "Usage: $0 INTERFACE PRIVATE_IPV4_CIDR" >&2
    exit 2
fi
.venv/bin/python deploy/intranet.py "$1" "$2" --check
.venv/bin/python -c 'from app.main import app'
root=${PWD//%/%%}
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$units"
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/bett-{classroom,intranet}.service; rmdir "$tmp"' EXIT
for name in classroom intranet; do
    after=""
    command='/usr/bin/bash ../start-classroom.sh'
    if [[ $name == intranet ]]; then
        after='Wants=bett-classroom.service
After=bett-classroom.service'
        command="/usr/bin/env .venv/bin/python deploy/intranet.py $1 $2"
    fi
    cat > "$tmp/bett-$name.service" <<EOF
[Unit]
Description=BETT 2027 $name
$after
StartLimitIntervalSec=0

[Service]
WorkingDirectory=$root
ExecStart=$command
Restart=always
RestartSec=10
NoNewPrivileges=true
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
EOF
done
systemd-analyze --user verify "$tmp"/*.service
if [[ $(loginctl show-user "$USER" -p Linger --value) != yes ]]; then
    loginctl enable-linger "$USER"
fi
install -m 644 "$tmp"/*.service "$units/"
systemctl --user daemon-reload
systemctl --user enable bett-classroom.service bett-intranet.service
echo "Enabled for next boot. Existing sessions have not been restarted."
