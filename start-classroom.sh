#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/classroom"
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --workers 1 --no-proxy-headers
