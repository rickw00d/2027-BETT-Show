#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/classroom"
py=.venv/bin/python
if [[ ! -x "$py" ]]; then
  echo 'Set up classroom/.venv first. See BENCHMARK.md.' >&2
  exit 1
fi
export OLLAMA_HOST=http://127.0.0.1:11434
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
export LLM_API_KEY=EMPTY MAX_TUTOR_TOKENS="${MAX_TUTOR_TOKENS:-600}"
model="${TUTOR_MODEL:-qwen2.5vl:7b}"
ollama show "$model" >/dev/null || { echo "Check local Ollama and run ollama pull $model" >&2; exit 1; }
ollama --version
if [[ $# -eq 0 ]]; then set -- 1 2 4 6 8 12 16 20 30; fi
exec "$py" run_class_test.py --count "${PUPILS:-30}" --parallel "$@" --rounds "${ROUNDS:-1}" \
  --device "${DEVICE:-$(uname -m)}" --model "$model" --base-url "$OLLAMA_HOST/v1"
