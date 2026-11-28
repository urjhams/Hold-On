#!/bin/sh
# Clones the stock Qwen3-0.6B Q8_0 GGUF into HoldOn/Models/ (bundled as a plain resource, KB§14). *.gguf is gitignored.
# cp -c = APFS clone: no extra disk space. Later the trained model replaces it (same file name, or a Documents override).
set -eu
SRC="${1:-$HOME/Downloads/bbh-cache/models/Qwen3-0.6B-Q8_0.gguf}"
mkdir -p HoldOn/Models
cp -c "$SRC" HoldOn/Models/Qwen3-0.6B-Q8_0.gguf 2>/dev/null || cp "$SRC" HoldOn/Models/Qwen3-0.6B-Q8_0.gguf
echo "model: HoldOn/Models/Qwen3-0.6B-Q8_0.gguf from $SRC"
