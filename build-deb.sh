#!/bin/sh
set -eu
umask 022
cd "$(dirname "$0")"
output=${1:-mdview_1.0.0_all.deb}
staging=$(mktemp -d)
chmod 755 "$staging"
trap 'rm -rf "$staging"' EXIT HUP INT TERM
install -d "$staging/DEBIAN" "$staging/usr/bin" "$staging/usr/share/applications" "$staging/usr/share/icons/hicolor/scalable/apps" "$staging/usr/share/doc/mdview"
install -m755 mdview.py "$staging/usr/bin/mdview"
install -m644 mdview.desktop "$staging/usr/share/applications/mdview.desktop"
install -m644 mdview.svg "$staging/usr/share/icons/hicolor/scalable/apps/mdview.svg"
install -m644 README.md "$staging/usr/share/doc/mdview/README.md"
install -m644 LICENSE "$staging/usr/share/doc/mdview/copyright"
install -m644 example.md "$staging/usr/share/doc/mdview/example.md"
size=$(find "$staging/usr" -printf '%y %s\n' | awk '{n += ($1=="f" ? int(($2+1023)/1024) : 1)} END {print n}')
cat > "$staging/DEBIAN/control" <<CONTROL
Package: mdview
Version: 1.0.0
Architecture: all
Installed-Size: $size
Maintainer: MDView Reader maintainers <54738188+KhudadadKhawari@users.noreply.github.com>
Section: utils
Priority: optional
Depends: python3 (>= 3.10), python3-tk, python3-markdown-it, python3-cairo
Description: Native Markdown viewer with rendered and raw views
 Render local Markdown documents with Tk widgets, without a browser engine.
CONTROL
dpkg-deb --root-owner-group --build "$staging" "$output"
