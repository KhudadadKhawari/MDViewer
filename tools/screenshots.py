#!/usr/bin/python3
"""Capture only the app window, on a private Xvfb display, using fixed fixtures."""
import os
from pathlib import Path
import sys
import tkinter as tk

import gi
gi.require_version('Gdk', '3.0')
gi.require_version('GdkX11', '3.0')
from gi.repository import Gdk, GdkX11

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mdview import Viewer


def capture():
    if not os.environ.get('MDVIEW_VIRTUAL_DISPLAY'):
        raise SystemExit('Run tools/screenshots.sh to create a private display.')
    out = ROOT / 'store' / 'screenshots'
    out.mkdir(parents=True, exist_ok=True)
    root = tk.Tk(className='MDViewer')
    root.geometry('1440x900+0+0')
    view = Viewer(root)
    root.update()
    window = GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(), root.winfo_id())

    def shot(name, sample, theme='dark', mode='rendered', find=None, column=None):
        view.hide_find()
        view.apply_theme(theme)
        view.set_mode(mode)
        view.open_path(ROOT / sample)
        root.update()
        while view.reflow_timer:
            root.tk.dooneevent(0)
        if find:
            view.query.set(find)
            view.show_find()
        if column:
            pos = view.text.search(column, '1.0')
            x, y, _, height = view.text.bbox(pos)
            view.text.event_generate('<Control-ButtonPress-1>', x=x+1, y=y+height//2)
            view.text.event_generate('<Control-ButtonRelease-1>', x=x+1, y=y+height//2)
            assert view.selection.selected().startswith(column + '\n')
        root.update()
        assert view.path == ROOT / sample
        pix = Gdk.pixbuf_get_from_window(window, 0, 0, root.winfo_width(), root.winfo_height())
        pix.savev(str(out / name), 'png', [], [])

    try:
        shot('01-reading.png', 'example.md')
        shot('02-tables.png', 'samples/island-trails.md', 'light', column='Distance')
        shot('03-source.png', 'samples/rain-garden.md', mode='raw')
        shot('04-search.png', 'samples/rain-garden.md', 'light', find='rain')
    finally:
        root.destroy()


if __name__ == '__main__':
    capture()
