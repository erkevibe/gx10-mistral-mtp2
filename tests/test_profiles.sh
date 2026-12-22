#!/usr/bin/env bash
# Check the two model selections without Docker, network access or a GPU.
set -euo pipefail
cd "$(dirname "$0")/.."
unset MISTRAL_PROFILE MODEL_DIR UNCENSORED_MODEL_DIR
(
    source ./common.sh
    [[ $MODEL_REPO == mistralai/NemoChonk-Nano-95B-A7B-Preview ]]
    [[ $MODEL_DIR == "$HOME/models/NemoChonk-Nano-95B-A7B-Preview" ]]
    [[ $CONTAINER == gx10-mistral-mtp2 && $WEIGHTS == "$PWD/weights.sha256" ]]
)
(
    export MISTRAL_PROFILE=uncensored MODEL_DIR=/stock
    source ./common.sh
    [[ $MODEL_REPO == OpenUncensored/NemoChonk-Nano-95B-A7B-Uncensored ]]
    [[ $MODEL_DIR == "$HOME/models/OpenUncensored-NemoChonk-Nano-95B-A7B-Uncensored" ]]
    [[ $CONTAINER == gx10-mistral-mtp2-uncensored && $WEIGHTS == "$PWD/uncensored.sha256" ]]
    [[ $MODEL_REV =~ ^[0-9a-f]{40}$ ]]
    [[ $(grep -Ec '^[0-9a-f]{64}  consolidated-.*\.safetensors$' "$WEIGHTS") == 4 ]]
)
(
    export MISTRAL_PROFILE=uncensored UNCENSORED_MODEL_DIR=/another/path
    source ./common.sh
    [[ $MODEL_DIR == /another/path ]]
)
if MISTRAL_PROFILE=unknown bash ./common.sh 2>/dev/null; then exit 1; fi
if MISTRAL_PROFILE=uncensored UNCENSORED_MODEL_DIR=relative bash ./common.sh 2>/dev/null; then exit 1; fi
echo 'OK: stock and uncensored profiles'
