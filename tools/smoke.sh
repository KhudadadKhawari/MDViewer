#!/bin/sh
# Run only on an isolated test display with an installed package.
set -eu
cd "$(dirname "$0")/.."
sample=$(mktemp "$HOME/sky-guide-XXXXXX.md")
trap 'rm -f "$sample"' EXIT
cp example.md "$sample"
if [ "$#" -eq 0 ]; then set -- snap run mdviewer; fi
timeout 45s "$@" "$sample" &
app=$!
# xdotool searches the legacy WM_NAME, where X11 can misencode the em dash.
# Match the unique filename and the app name without assuming a text encoding.
pattern="^$(basename "$sample" .md)[.]md.*MDViewer$"
window=$(timeout 35s xdotool search --sync --onlyvisible --name "$pattern" | head -1)
if [ -z "$window" ]; then
    echo 'The sample did not open in MDViewer.' >&2
    xdotool search --onlyvisible --name '.*' getwindowname %@ >&2 || true
    exit 1
fi
xdotool getwindowname "$window"
xdotool windowfocus --sync "$window"
xdotool key ctrl+e
xdotool key ctrl+t
xdotool key ctrl+e
xdotool key ctrl+q
wait "$app"
cmp example.md "$sample"
