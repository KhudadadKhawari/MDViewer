#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export GDK_BACKEND=x11 MDVIEW_VIRTUAL_DISPLAY=1
exec xvfb-run -a -s '-screen 0 1600x1000x24 -dpi 96 -nolisten tcp' /usr/bin/python3 tools/screenshots.py
