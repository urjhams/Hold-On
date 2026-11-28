#!/bin/sh
# Clones the model GGUF into HoldOn/Models/ (bundled as a plain resource, KB§14). *.gguf is gitignored.
# Default: the trained v1 model built by ml/merge_convert.py. cp -c = APFS clone (no extra disk).
set -eu
SRC="${1:-models/scam-qwen3-0.6b-Q8_0.gguf}"
NAME="${2:-scam-qwen3-0.6b-Q8_0.gguf}"
mkdir -p HoldOn/Models
rm -f HoldOn/Models/*.gguf
cp -c "$SRC" "HoldOn/Models/$NAME" 2>/dev/null || cp "$SRC" "HoldOn/Models/$NAME"
echo "model: HoldOn/Models/$NAME from $SRC"
