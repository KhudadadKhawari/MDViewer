#!/bin/sh
# Render the app's own vector mark at the Snap Store's recommended size.
set -eu
cd "$(dirname "$0")/.."
/usr/bin/python3 - <<'PY'
import cairo
import gi
gi.require_version('Rsvg', '2.0')
from gi.repository import Rsvg
icon = Rsvg.Handle.new_from_file('mdview.svg')
surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 512, 512)
bounds = Rsvg.Rectangle()
bounds.width = bounds.height = 512
icon.render_document(cairo.Context(surface), bounds)
surface.write_to_png('snap/gui/mdview-reader.png')
PY
