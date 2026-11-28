#!/bin/zsh
# Renders every design/pitch/*.html and *.svg to PNG at 2x with headless Chrome (local files only, no network).
# Usage: zsh design/pitch/render.sh            (from the repo root)
set -e
cd "${0:A:h}"
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
render() { # file width height
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
    --window-size=$2,$3 --screenshot="$PWD/${1%.*}.png" "file://$PWD/$1" >/dev/null 2>&1
  echo "rendered ${1%.*}.png"
}
render hero.html 1600 900
render architecture.html 1600 900
render numbers-slide.html 1920 1080
