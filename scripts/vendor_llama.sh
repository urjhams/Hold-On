#!/bin/sh
# Copies the prebuilt llama.cpp xcframework (tag b12728, ios-arm64 + macOS only, no simulator; KB§4) into Vendor/.
# Source: the local cache, or the official release asset llama-b12728-xcframework.zip from github.com/ggml-org/llama.cpp.
set -eu
SRC="${1:-$HOME/Downloads/bbh-cache/xcframework-b12728/llama.xcframework}"
mkdir -p Vendor
rm -rf Vendor/llama.xcframework
cp -R "$SRC" Vendor/llama.xcframework
echo "vendored $(basename "$SRC") from $SRC"
