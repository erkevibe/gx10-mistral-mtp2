#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export NEMO_HOME="$ROOT/.runtime/engine"
export MODEL_DIR="${MODEL_DIR:-$HOME/models/NemoChonk-Nano-95B-A7B-Preview}"
export CONTAINER=gx10-mistral-mtp2
export PORT="${ENGINE_PORT:-8000}"
export IMAGE=vllm/vllm-omni:nightly-f6e0087788a977e906200deb77e2605f5a9ca5d1
export PATCH="$ROOT/.runtime/vllm.patch"
RECIPE="$ROOT/.runtime/spark"
REF=49cdecb3b27f238efdb51fa3446a8dcff3a19a10
FORK=16916ca8d880553d3fa46e40715654c1b6d2f2c3
[[ $MODEL_DIR == /* && $PORT =~ ^[0-9]{1,5}$ ]] || { echo 'Use an absolute MODEL_DIR and numeric ENGINE_PORT' >&2; exit 2; }
check_container() {
    if docker inspect --type container "$CONTAINER" >/dev/null 2>&1; then
        local mounts
        mounts=$(docker inspect --type container -f '{{range .Mounts}}{{println .Destination .Source}}{{end}}' "$CONTAINER")
        for pair in "/work $NEMO_HOME" "/model $(realpath "$MODEL_DIR")" "/recipe $RECIPE"; do
            grep -Fxq "$pair" <<<"$mounts" || { echo "Different mounts on existing $CONTAINER" >&2; exit 1; }
        done
    fi
}
