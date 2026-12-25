#!/bin/bash
# Executed inside a disposable Fedora or Arch Linux container on GitHub Actions.
set -euo pipefail
case "$1" in
    fedora)
        dnf -y install rpm-build xorg-x11-server-Xvfb xdotool dejavu-sans-fonts dejavu-sans-mono-fonts
        mkdir -p "$HOME/rpmbuild/SOURCES"
        cp /src/mdviewer-*.tar.gz "$HOME/rpmbuild/SOURCES/"
        rpmbuild -bb /src/packaging/mdviewer.spec
        cp "$HOME"/rpmbuild/RPMS/noarch/mdviewer-*.rpm /out/
        dnf -y install /out/*.rpm
        rpm -q mdviewer
        ;;
    arch)
        pacman -Syu --noconfirm --needed base-devel xorg-server-xvfb xdotool ttf-dejavu
        useradd --create-home builder
        cd /home/builder
        cp /src/packaging/PKGBUILD /src/mdviewer-*.tar.gz .
        digest=$(sha256sum mdviewer-*.tar.gz | cut -d' ' -f1)
        printf "\nsha256sums=('%s')\n" "$digest" >> PKGBUILD
        runuser -u builder -- makepkg --nodeps --noconfirm
        cp mdviewer-*-any.pkg.tar.zst /out/
        pacman -U --noconfirm /out/*.pkg.tar.zst
        pacman -Q mdviewer
        ;;
    *) exit 2 ;;
esac
# Install the built package with its native package manager before smoke testing.
mdview --version
cmp /src/example.md /usr/share/mdviewer/example.md
export DISPLAY=:99
Xvfb "$DISPLAY" -screen 0 1600x1000x24 -nolisten tcp &
display_pid=$!
trap 'kill "$display_pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    if xdotool getdisplaygeometry >/dev/null 2>&1; then break; fi
    sleep 0.2
done
xdotool getdisplaygeometry
sh /src/tools/smoke.sh mdview
# Exercise the installed resource path and Tk 8/9 non-BMP text indexing.
python3 - <<'PY'
import runpy
import tkinter as tk

app = runpy.run_path('/usr/bin/mdview')
root = tk.Tk()
root.withdraw()
viewer = app['Viewer'](root)
viewer.safe_open = viewer.open_path
viewer.example()
assert viewer.path.name == 'example.md' and viewer.has_tables
probe = tk.Text(root)
probe.insert('1.0', '🌲A')
assert probe.index('end-1c') == f"1.{app['tk_length']('🌲A')}"
root.destroy()
PY
