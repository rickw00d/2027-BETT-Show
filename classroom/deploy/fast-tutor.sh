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
port=${BETT_TUTOR_PORT:-18181}
slots=${BETT_TUTOR_SLOTS:-50}
batch=${BETT_TUTOR_BATCH:-4096}
ubatch=${BETT_TUTOR_UBATCH:-1024}
for n in "$port" "$slots" "$batch" "$ubatch"; do
    [[ $n =~ ^[1-9][0-9]{0,4}$ ]] || { echo "Invalid tutor parameter" >&2; exit 1; }
done
(( port <= 65535 && slots <= 50 && ubatch <= batch && batch <= 8192 )) || exit 1
exec "$lib/llama-server" --host 127.0.0.1 --port "$port" -m "$models/blobs/${digest/:/-}" -a "$model" -ngl 99 -np "$slots" -c "$((slots * 8192))" -fa on -cb -b "$batch" -ub "$ubatch" --reasoning off --no-webui --no-slots --cors-origins "http://127.0.0.1:$port" --api-key-file "${BETT_TUTOR_KEY_FILE:?}" --log-verbosity 2
