#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p "$NEMO_HOME"
fetch_source() {
    local dst=$1 url=$2 rev=$3
    if [[ ! -e "$dst" ]]; then
        git init -q "$dst"
        git -C "$dst" remote add origin "$url"
    fi
    if ! git -C "$dst" rev-parse --verify HEAD >/dev/null 2>&1; then
        git -C "$dst" fetch --depth=1 "$url" "$rev"
        git -C "$dst" checkout --detach FETCH_HEAD
    fi
    [[ $(git -C "$dst" rev-parse HEAD) == "$rev" ]] || { echo "Unexpected revision in $dst" >&2; exit 1; }
}
apply_once() {
    if ! git -C "$1" apply --reverse --check "$2" 2>/dev/null; then
        git -C "$1" apply --check "$2"
        git -C "$1" apply "$2"
    fi
}
fetch_source "$RECIPE" https://github.com/tonyd2wild/Mistral5-NemoChonk-Nano-DGX-Spark.git "$REF"
(
    cd "$RECIPE"
    sha256sum -c - <<'SUMS'
7998cb0b4087518f814f2580ce3d67d9426d23a722323132cb26497fcead4133  patches/all_patches.diff
b1cf433d204e678be04f04211460acbc8768e2704fb5efee2e42f992ab6c9ebe  patches/shortlist_union_40704.json
SUMS
)
apply_once "$RECIPE" "$ROOT/patches/runtime.patch"
fetch_source "$NEMO_HOME/src" https://github.com/mistral/Mistral5-NemoChonk-Preview.git "$FORK"
cat "$RECIPE/patches/all_patches.diff" "$ROOT/patches/tekken.patch" > "$PATCH"
apply_once "$NEMO_HOME/src" "$PATCH"
(cd "$NEMO_HOME/src" && echo '0d87f7af1b79808c58900741faf6c875a0e45d79e6184631ea2cb9dc508d4337  vllm/config/reasoning.py' | sha256sum -c -)
(cd "$NEMO_HOME/src" && sha256sum --quiet -c "$ROOT/patches/engine.sha256")
