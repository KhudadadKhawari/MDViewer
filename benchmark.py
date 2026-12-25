#!/usr/bin/python3
"""Measure Tk event processing through the last pending table reflow."""
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from time import perf_counter
import tkinter as tk

from mdview import Viewer, VERSION


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('document', type=Path, nargs='?', default=Path(__file__).with_name('example.md'))
    args = parser.parse_args()
    root = tk.Tk(className='MDViewer')
    root.geometry('1060x740')
    viewer = Viewer(root)

    def measure(action):
        start = perf_counter()
        action()
        root.update()
        while viewer.reflow_timer:
            root.tk.dooneevent(0)
        root.update()
        return round(1000 * (perf_counter() - start), 1)

    print(f'MDViewer {VERSION} — milliseconds')
    print('Open and display', measure(lambda: viewer.open_path(args.document)))
    actions = [
        ('Button hover', lambda i: viewer.open_button.state(['active' if i % 2 else '!active'])),
        ('Theme switch', lambda i: viewer.toggle_theme()),
        ('Resize', lambda i: root.geometry('1160x740' if i % 2 else '1060x740')),
    ]
    for name, action in actions:
        samples = [measure(lambda: action(i)) for i in range(1, 4)]
        print(name, median(samples), samples)
    root.destroy()


if __name__ == '__main__':
    main()
