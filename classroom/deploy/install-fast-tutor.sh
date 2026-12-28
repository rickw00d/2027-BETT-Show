#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
units="$HOME/.config/systemd/user"
key="$HOME/.config/bett-classroom/fast-tutor.key"
mkdir -p "$units/bett-classroom.service.d" "$(dirname "$key")"
if [[ ! -s "$key" ]]; then
  (umask 077; set -C; python3 -c 'import secrets;print(secrets.token_hex(32))' > "$key")
fi
cat > "$units/bett-fast-tutor.service" <<UNIT
[Unit]
Description=BETT local GPU tutor with 50 pre-warmed slots
StartLimitIntervalSec=600
StartLimitBurst=3
[Service]
WorkingDirectory=$PWD
Environment="BETT_TUTOR_KEY_FILE=$key"
ExecStart=/usr/bin/bash deploy/fast-tutor.sh
ExecStartPost=/usr/bin/bash -c 'exec .venv/bin/python warm_tutor.py'
TimeoutStartSec=360
Restart=on-failure
RestartSec=5
[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
if [[ ${1:-} != --switch-ready ]]; then systemctl --user restart bett-fast-tutor.service; fi
systemctl --user is-active --quiet bett-fast-tutor.service
systemctl --user enable bett-fast-tutor.service
echo "Ready. Run with --activate between classes to switch the classroom."
if [[ ${1:-} == --activate || ${1:-} == --switch-ready ]]; then
cat > "$units/bett-classroom.service.d/fast-tutor.conf" <<UNIT
[Unit]
Wants=bett-fast-tutor.service
After=bett-fast-tutor.service
[Service]
Environment="BETT_TUTOR_KEY_FILE=$key"
Environment=TUTOR_BASE_URL=http://127.0.0.1:18181/v1
Environment=TUTOR_MODEL=qwen2.5vl:7b
Environment=MAX_TUTOR_GENERATIONS=50
UNIT
systemctl --user daemon-reload
systemctl --user restart bett-classroom
fi
