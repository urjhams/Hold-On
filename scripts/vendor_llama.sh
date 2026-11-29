#!/bin/sh
# Copies the prebuilt llama.cpp xcframework (tag b12728, ios-arm64 + macOS only, no simulator; KB§4) into Vendor/.
# Source: the local cache, or the official release asset llama-b12728-xcframework.zip from github.com/ggml-org/llama.cpp.
# Provenance (Aikido): the whole tree must match a pinned SHA-256 (every file except .DS_Store) before it is copied.
set -eu
SRC="${1:-$HOME/Downloads/bbh-cache/xcframework-b12728/llama.xcframework}"
PINNED="25d5be9a9f42d3b09a312391c8be707209b00966a60cfbdbf14aad8d780bffcc"
ACTUAL="$(cd "$(dirname "$SRC")" && find "$(basename "$SRC")" -type f ! -name .DS_Store | LC_ALL=C sort | xargs shasum -a 256 | shasum -a 256 | cut -d' ' -f1)"
if [ "$ACTUAL" != "$PINNED" ]; then
  echo "refusing: $SRC tree sha256 $ACTUAL does not match the pinned b12728 $PINNED" >&2
  exit 1
fi
mkdir -p Vendor
rm -rf Vendor/llama.xcframework
cp -R "$SRC" Vendor/llama.xcframework
echo "vendored $(basename "$SRC") from $SRC (sha256 ok)"
