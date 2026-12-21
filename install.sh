#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
[[ $(uname -m) == aarch64 ]] || { echo 'Requires Linux aarch64 with NVIDIA GB10' >&2; exit 1; }
docker info >/dev/null
check_container
(cd "$MODEL_DIR" && sha256sum -c "$ROOT/weights.sha256")
"$ROOT/prepare.sh"
cd "$NEMO_HOME"
wheel_sha=580cdc7b90b56f04fa707fa7a9bd03b9415faa99655034de06d788d24af5f65a
if [[ ! -f vllm.whl ]]; then
    curl -fL --retry 5 -C - -o vllm.whl.part 'https://wheels.vllm.ai/5443de9e975463966b139b7d0432f074b3f0cfc2/vllm-0.35.0rc1.dev1031%2Bg5443de9e9-cp311-abi3-manylinux_2_28_aarch64.whl'
    echo "$wheel_sha  vllm.whl.part" | sha256sum -c -
    mv vllm.whl.part vllm.whl
fi
echo "$wheel_sha  vllm.whl" | sha256sum -c -
bash "$RECIPE/scripts/install.sh"
