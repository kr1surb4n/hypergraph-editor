#!/usr/bin/env bash
# Copies the text files of a folder into another one.
from="${1:-.}"
to="${2:-/tmp/copies}"

# Copies one file and says so.
copy_one() {
    local file="$1"
    cp "$file" "$to/"
    echo "copied $file"
}

mkdir -p "$to"
for file in "$from"/*.txt; do
    if [ -f "$file" ]; then
        copy_one "$file"
    else
        echo "nothing to copy"
    fi
done
