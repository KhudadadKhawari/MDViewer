#!/bin/sh
# Run only on an isolated test display with the local snap already installed.
set -eu
cd "$(dirname "$0")/.."
sample=$(mktemp "$HOME/sky-guide-XXXXXX.md")
trap 'rm -f "$sample"' EXIT
cp example.md "$sample"
timeout 45s snap run mdview-reader "$sample" &
app=$!
window=$(timeout 35s xdotool search --sync --onlyvisible --name "$(basename "$sample") — MDView Reader" | head -1)
test -n "$window"
xdotool windowfocus --sync "$window"
xdotool key ctrl+e
xdotool key ctrl+t
xdotool key ctrl+e
xdotool key ctrl+q
wait "$app"
cmp example.md "$sample"
