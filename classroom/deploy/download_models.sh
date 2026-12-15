#!/usr/bin/env bash
# 出發前在有網路的地方執行：把模型下載到本機快取，展場完全離線也能啟動。
set -euo pipefail
pip install -q -U "huggingface_hub[cli]"
huggingface-cli download "${TUTOR_MODEL:-openai/gpt-oss-20b}"
huggingface-cli download "${GRADER_MODEL:-Qwen/Qwen3-VL-30B-A3B-Instruct-FP8}"
echo "完成。模型位於 ${HF_HOME:-$HOME/.cache/huggingface}"
