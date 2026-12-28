#!/usr/bin/env bash
set -euo pipefail
lib=${OLLAMA_LIB:-/usr/local/lib/ollama}
models=${OLLAMA_MODELS:-/usr/share/ollama/.ollama/models}
model=qwen2.5vl:7b
manifest="$models/manifests/registry.ollama.ai/library/${model/:/\/}"
digest=$(python3 -c 'import json,sys
print(next(layer["digest"] for layer in json.load(open(sys.argv[1]))["layers"] if layer["mediaType"]=="application/vnd.ollama.image.model"))' "$manifest")
export LD_LIBRARY_PATH="$lib:$lib/cuda_v13:${LD_LIBRARY_PATH:-}"
export GGML_BACKEND_PATH="$lib/cuda_v13/libggml-cuda.so"
test -r "$GGML_BACKEND_PATH" || { echo "CUDA backend unavailable" >&2; exit 1; }
exec "$lib/llama-server" --host 127.0.0.1 --port 18181 -m "$models/blobs/${digest/:/-}" -a "$model" -ngl 99 -np 50 -c 409600 -fa on -b 4096 -ub 1024 --reasoning off --no-webui --no-slots --cors-origins http://127.0.0.1:18181 --api-key-file "${BETT_TUTOR_KEY_FILE:?}" --log-verbosity 2
