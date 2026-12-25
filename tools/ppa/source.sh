#!/usr/bin/env bash
# Run on a clean checkout. The packaging comes from main, the app from the selected commit.
set -euo pipefail
series=$1
revision=$2
commit=$3
output=$4
case "$series" in
  jammy) release=22.04 ;;
  noble) release=24.04 ;;
  resolute) release=26.04 ;;
  *) echo 'Unsupported Ubuntu series' >&2; exit 2 ;;
esac
[[ $revision =~ ^[1-9][0-9]{0,4}$ && $commit =~ ^[0-9a-f]{40}$ ]]
version=$(git show "$commit:mdview.py" | sed -n "s/^VERSION = '\([0-9.]*\)'$/\1/p")
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
if [[ -n ${RELEASE_TAG:-} && $RELEASE_TAG != "v$version" ]]; then
  echo 'The app version and release tag differ.' >&2
  exit 1
fi
pkgver="$version-0ppa$release.$revision"
# A PPA keeps one orig tarball per upstream version, shared by all series.
mkdir -p "$output"
output=$(realpath "$output")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
orig="mdview_$version.orig.tar.gz"
git archive --format=tar --prefix="mdview-$version/" "$commit" -- \
  mdview.py mdview.desktop mdview.svg README.md LICENSE example.md samples \
  packaging/install.sh test_mdview.py tools/smoke.sh | gzip -n > "$tmp/$orig"
tar -xzf "$tmp/$orig" -C "$tmp"
tree="$tmp/mdview-$version"
mkdir -p "$tree/debian/source"
cp debian/{control,rules,copyright} "$tree/debian/"
cp debian/source/format "$tree/debian/source/"
stamp=$(git show -s --format=%cD "$commit")
cat > "$tree/debian/changelog" <<CHANGELOG
mdview ($pkgver) $series; urgency=medium

  * Package MDViewer $version for Ubuntu $release (PPA revision $revision).
  * Upstream commit $commit.

 -- MDViewer maintainers <54738188+KhudadadKhawari@users.noreply.github.com>  $stamp
CHANGELOG
(
  cd "$tree"
  dpkg-buildpackage -S -sa -us -uc -d
)
cp "$tmp/$orig" "$tmp/mdview_$pkgver".{dsc,debian.tar.*} \
  "$tmp/mdview_${pkgver}_source".{changes,buildinfo} "$output/"
grep -Fx 'Architecture: source' "$output"/*.changes
grep -Fx "Distribution: $series" "$output"/*.changes
echo "Prepared mdview $pkgver for $series"
