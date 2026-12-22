#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"
mkdir -p "$MODEL_DIR"
cd "$MODEL_DIR"
while read -r hash file; do
    if [[ -e "$file" ]]; then echo "$hash  $file" | sha256sum -c -; continue; fi
    url="https://huggingface.co/$MODEL_REPO/resolve/$MODEL_REV/$file"
    curl -fL --retry 5 -C - -o "$file.part" "$url"
    echo "$hash  $file.part" | sha256sum -c -
    mv -n "$file.part" "$file"
done < "$WEIGHTS"
