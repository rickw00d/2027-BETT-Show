#!/usr/bin/env bash
# 在 EdgeXpert 上啟動展場網站(port 8000，對展場本地網路開放)。
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m pip install -q -r requirements.txt
exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --no-proxy-headers
