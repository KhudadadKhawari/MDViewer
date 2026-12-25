#!/bin/bash
# Clean Ubuntu container, no credentials. Use only the source upload as input.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
. /etc/os-release
grep -Fx "Distribution: $VERSION_CODENAME" /source/*.changes
apt-get -o Acquire::Retries=3 update -qq
apt-get install -y --no-install-recommends build-essential debhelper dpkg-dev \
  xvfb xauth xdotool fonts-dejavu-core
mkdir /build
cd /build
dpkg-source -x /source/*.dsc reader
cd reader
dpkg-buildpackage -b -us -uc
apt-get install -y --no-install-recommends ../mdview_*_all.deb
mdview --version
cmp /usr/bin/mdview mdview.py
cmp /usr/share/mdviewer/example.md example.md
xvfb-run -a -s '-screen 0 1600x1000x24' sh tools/smoke.sh mdview
