#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
# Desktop launchers contain the literal SNAP variable until snapd installs them.
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
sed 's|${SNAP}|/snap/mdviewer/current|g' snap/gui/mdviewer.desktop > "$dir/mdviewer.desktop"
desktop-file-validate mdview.desktop "$dir/mdviewer.desktop"
/usr/bin/python3 - <<'PY'
import ast
from pathlib import Path
import struct
import yaml
snap = yaml.safe_load(Path('snap/snapcraft.yaml').read_text())
app = ast.parse(Path('mdview.py').read_text())
values = {n.targets[0].id: n.value.value for n in app.body if isinstance(n, ast.Assign)
          and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)}
assert values['VERSION'] == snap['version']
assert values['APP'] == snap['title']
assert 'Version: ' + snap['version'] in Path('build-deb.sh').read_text()
spec = Path('packaging/mdviewer.spec').read_text().splitlines()
assert next(line.split()[1] for line in spec if line.startswith('Version:')) == snap['version']
assert 'pkgver=' + snap['version'] in Path('packaging/PKGBUILD').read_text().splitlines()
assert snap['license'] == 'MIT' and Path('LICENSE').read_text().startswith('MIT License')
assert snap['confinement'] == 'strict'
assert 'Exec=' + snap['name'] + ' %f' in Path('snap/gui/mdviewer.desktop').read_text()
assert len(snap['summary']) <= 78
def size(p):
    data = p.read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    return struct.unpack('>II', data[16:24])
assert size(Path(snap['icon'])) == (512, 512)
screens = sorted(Path('store/screenshots').glob('*.png'))
assert len(screens) == 4 and all(size(p) == (1440, 900) for p in screens)
print(snap['title'], snap['version'], 'metadata and assets OK')
PY
