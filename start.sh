#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ -x "$NEMO_HOME/venv/bin/vllm" && -f "$MODEL_DIR/params.json" ]] || { echo 'Run ./install.sh first' >&2; exit 1; }
check_container
printf 'Starting %s at %s in %s\n' "$MODEL_REPO" "$MODEL_REV" "$CONTAINER"
export MTP=1 MTP_TOKENS=2 SHORTLIST=1 SPARSE_W2=1 GMU=0.78 VARIANT=E32 WAIT=1
export MAXLEN=1048576 MAXSEQS=16 MAXBATCHED=8192
case "${1:-s2}" in
    s0) export MTP=0 ;;
    s1) export MTP_TOKENS=1 ;;
    s2) ;;
    s3) export MTP_TOKENS=3 ;;
    *) echo 'Usage: ./start.sh [s0|s1|s2|s3]' >&2; exit 2 ;;
esac
python3 - "$PORT" <<'PY'
import socket,sys
with socket.socket() as s:
    s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    s.bind(('127.0.0.1',int(sys.argv[1])))
PY
exec bash "$RECIPE/scripts/start.sh"
