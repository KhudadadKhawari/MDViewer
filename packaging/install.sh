#!/bin/sh
# Called from the unpacked source tree by all native Linux package builders.
set -eu
root=${1:?package staging directory required}
install -Dm755 mdview.py "$root/usr/bin/mdview"
install -Dm644 mdview.desktop "$root/usr/share/applications/mdview.desktop"
install -Dm644 mdview.svg "$root/usr/share/icons/hicolor/scalable/apps/mdview.svg"
install -Dm644 README.md "$root/usr/share/doc/mdview/README.md"
install -Dm644 example.md "$root/usr/share/mdviewer/example.md"
