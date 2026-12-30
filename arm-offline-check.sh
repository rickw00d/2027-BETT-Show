#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
umask 077
state="$HOME/.local/state/bett-classroom"
units="$HOME/.config/systemd/user"
mkdir -p "$state" "$units"
test "$(loginctl show-user "$(id -un)" -p Linger --value)" = yes
classroom/.venv/bin/python -c 'import httpx, PIL'
cat > "$units/bett-offline-check.service" <<EOF
[Unit]
Description=BETT next boot local classroom probes
ConditionPathExists=%h/.local/state/bett-classroom/offline-armed
[Service]
Type=oneshot
WorkingDirectory=$PWD/classroom
ExecStart=/usr/bin/env .venv/bin/python offline_check.py
TimeoutStartSec=900
UMask=0077
[Install]
WantedBy=default.target
EOF
systemd-analyze --user verify "$units/bett-offline-check.service"
systemctl --user daemon-reload
systemctl --user enable bett-offline-check.service
cat /proc/sys/kernel/random/boot_id > "$state/offline-armed"
echo "Armed for next boot. Logs: $state/boot-*.log"
