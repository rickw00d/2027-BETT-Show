#!/usr/bin/env bash
# 在 EdgeXpert 上啟動兩個 vLLM 服務(家教 + 手寫批改)。
#
# ⚠ 未確認項目(第一次上機請逐一驗證)：
#   - VLLM_IMAGE 的正確 tag：請到 NGC 查 nvcr.io/nvidia/vllm 支援 GB10 / ARM64 的最新版本
#   - Qwen3-VL FP8 權重在 GB10 上的支援度；不行就改用 BF16 版(約 61 GiB，需調降 gpu-memory-utilization 配置)
#   - gpu-memory-utilization 在統一記憶體上的實際語意(以 vLLM 啟動 log 的 KV cache 大小為準)
#
# 記憶體配置(128 GB 統一記憶體，約 119 GiB)：
#   家教 gpt-oss-20b      0.25 → 約 30 GiB(權重 ~13 GiB + KV ~15 GiB)
#   批改 Qwen3-VL FP8     0.40 → 約 48 GiB(權重 ~31 GiB + KV/影像 ~15 GiB)
#   保留給 OS / 後端 / 瀏覽器  約 40 GiB
set -euo pipefail

VLLM_IMAGE="${VLLM_IMAGE:-nvcr.io/nvidia/vllm:REPLACE_WITH_TAG}"
HF_CACHE="${HF_CACHE:-$HOME/.cache/huggingface}"

TUTOR_MODEL="${TUTOR_MODEL:-openai/gpt-oss-20b}"
GRADER_MODEL="${GRADER_MODEL:-Qwen/Qwen3-VL-30B-A3B-Instruct-FP8}"

# 展場離線：模型請事先下載到 HF_CACHE，並強制離線模式
COMMON=(--rm -d --gpus all --ipc=host --network host
        -v "$HF_CACHE:/root/.cache/huggingface"
        -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1)

docker rm -f edge-tutor edge-grader 2>/dev/null || true

docker run "${COMMON[@]}" --name edge-tutor "$VLLM_IMAGE" \
  vllm serve "$TUTOR_MODEL" \
    --host 127.0.0.1 --port 8001 \
    --gpu-memory-utilization 0.25 \
    --max-model-len 8192 \
    --max-num-seqs 64

docker run "${COMMON[@]}" --name edge-grader "$VLLM_IMAGE" \
  vllm serve "$GRADER_MODEL" \
    --host 127.0.0.1 --port 8002 \
    --gpu-memory-utilization 0.40 \
    --max-model-len 8192 \
    --max-num-seqs 8 \
    --limit-mm-per-prompt '{"image": 1}'

echo "等待模型載入(首次可能需數分鐘)…"
for port in 8001 8002; do
  until curl -sf "http://127.0.0.1:$port/v1/models" >/dev/null; do sleep 5; done
  echo "  port $port ready"
done
