#!/bin/sh
# Clones the model GGUF into HoldOn/Models/ (bundled as a plain resource, KB§14). *.gguf is gitignored.
# Default: the trained v1 model built by ml/merge_convert.py. cp -c = APFS clone (no extra disk).
# Provenance (Aikido): the file must match a pinned SHA-256 before it is copied; a mismatch stops the build input.
# Only pinned, reviewed hashes are accepted: a new model means a reviewed edit of PINNED_V1 below, never a command-line hash.
set -eu
SRC="${1:-models/scam-qwen3-0.6b-Q8_0.gguf}"
NAME="${2:-scam-qwen3-0.6b-Q8_0.gguf}"
PINNED_V1="bf8c7588168955bcd7fad4fd1b888b4887acf413c101e37ccacfdbe952275a0b"   # trained v1 Q8_0 (distil labs Qwen3-0.6B, merged + converted with llama.cpp b12728)
EXPECTED="$PINNED_V1"
# Stage first, verify the staged copy, then move exactly that copy into place (no check-then-use race on $SRC).
STAGE="$(mktemp -d)"   # 0700, ours
trap 'rm -rf "$STAGE"' EXIT
cp -c "$SRC" "$STAGE/model.gguf" 2>/dev/null || cp "$SRC" "$STAGE/model.gguf"
ACTUAL="$(shasum -a 256 "$STAGE/model.gguf" | cut -d' ' -f1)"
if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "refusing: $SRC sha256 $ACTUAL does not match the pinned $EXPECTED" >&2
  exit 1
fi
mkdir -p HoldOn/Models
rm -f HoldOn/Models/*.gguf
mv "$STAGE/model.gguf" "HoldOn/Models/$NAME"
echo "model: HoldOn/Models/$NAME from $SRC (sha256 ok)"
