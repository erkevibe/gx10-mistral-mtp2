#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p "$MODEL_DIR"
cd "$MODEL_DIR"
while read -r hash file; do
    if [[ -e "$file" ]]; then echo "$hash  $file" | sha256sum -c -; continue; fi
    url="https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/resolve/734979ee6f2e51b194a223139ce58b00f7a6dde2/$file"
    curl -fL --retry 5 -C - -o "$file.part" "$url"
    echo "$hash  $file.part" | sha256sum -c -
    mv -n "$file.part" "$file"
done < "$ROOT/weights.sha256"
