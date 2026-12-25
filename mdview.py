#!/usr/bin/python3
"""MDView Reader: a local, read-only Markdown viewer."""
import argparse
import base64
import io
import os
import re
import tkinter as tk
import webbrowser
from bisect import bisect_right
from math import pi
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk
from urllib.parse import unquote, urlsplit

import cairo
from markdown_it import MarkdownIt

APP = 'MDView Reader'
VERSION = '1.0.0'
# Size in monospace characters so zoom and display scaling move the breakpoint.
MIN_PROSE_CHARS = 28
COLUMN_GAP_CHARS = 2
SUFFIXES = {'.md', '.markdown', '.mdown', '.mkd', '.mkdn'}
PARSER = MarkdownIt('commonmark', {'html': False}).enable(['table', 'strikethrough'])
THEMES = {
    'dark': dict(page='#161a21', text='#d8dfe8', heading='#f3f6fa', chrome='#1e242d',
                 button='#2b3440', hover='#343f4e', border='#323c48', disabled='#778597',
                 selection='#315c67', selection_text='#ffffff', active='#234441',
                 code='#212b36', code_text='#bfe9e3', inline='#273540',
                 table='#202933', table_head='#303d4b', quote='#adbccb',
                 link='#74dfc6', muted='#a3b1c2', rule='#566477', hit='#675529'),
    'light': dict(page='#ffffff', text='#303946', heading='#172233', chrome='#f4f6f8',
                  button='#e6ebef', hover='#dce4ea', border='#dce2e7', disabled='#84919e',
                  selection='#bde9df', selection_text='#152e30', active='#d3f1eb',
                  code='#f0f5f7', code_text='#1a5862', inline='#eaf2f3',
                  table='#f3f6f8', table_head='#e3ebf0', quote='#566679',
                  link='#087264', muted='#58697a', rule='#a6b5c3', hit='#ffebad'),
}


def photo(surface):
    buf = io.BytesIO()
    surface.write_to_png(buf)
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()))


def button_tile(color):
    """Give Tk a large solid center and a binary mask for fast X11 painting."""
    # An 18px image with 8px borders left a 2x2 repeat area. Repainting
    # a single button then required hundreds of transparent image copies.
    width, height, radius = 128, 48, 6
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_NONE)
    ctx.set_source_rgb(*(v / 255 for v in bytes.fromhex(color[1:])))
    right, bottom = width - radius, height - radius
    for i, (x, y) in enumerate(((right, radius), (right, bottom),
                                (radius, bottom), (radius, radius))):
        ctx.arc(x, y, radius, (i-1)*pi/2, i*pi/2)
    ctx.fill()
    return photo(surface)


def artwork(size, color, icon):
    """Draw anti-aliased toolbar symbols."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    ctx.scale(size / 24, size / 24)
    ctx.set_source_rgb(*(v / 255 for v in bytes.fromhex(color[1:])))
    ctx.set_line_width(1.9)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)

    def line(*points):
        ctx.move_to(*points[0])
        for point in points[1:]:
            ctx.line_to(*point)
        ctx.stroke()

    if icon == 'open':
        line((3, 18), (3, 5), (9, 5), (11, 8), (20, 8), (20, 11))
        line((3, 19), (6, 11), (22, 11), (19, 19), (3, 19))
    elif icon == 'reload':
        ctx.arc(12, 12, 8, -.22 * pi, 1.52 * pi)
        ctx.stroke()
        line((16, 3), (15, 9), (21, 9))
    elif icon == 'outline':
        ctx.rectangle(2.5, 4, 19, 16)
        ctx.stroke()
        line((9, 5), (9, 19))
    elif icon == 'rendered':
        line((2, 6), (8, 6), (12, 8), (16, 6), (22, 6), (22, 18),
             (16, 18), (12, 20), (8, 18), (2, 18), (2, 6))
        line((12, 8), (12, 19))
    elif icon == 'raw':
        line((6, 7), (1, 12), (6, 17))
        line((14, 4), (10, 20))
        line((18, 7), (23, 12), (18, 17))
    elif icon == 'wrap':
        line((3, 5), (21, 5))
        line((3, 11), (17, 11))
        ctx.arc(17, 15, 4, -pi/2, pi/2)
        ctx.stroke()
        line((17, 19), (11, 19))
        line((14, 16), (11, 19), (14, 22))
        line((3, 18), (6, 18))
    elif icon == 'find':
        ctx.arc(10, 10, 6.8, 0, 2*pi)
        ctx.stroke()
        line((15, 15), (21, 21))
    elif icon == 'sun':
        ctx.arc(12, 12, 4, 0, 2*pi)
        ctx.stroke()
        ctx.translate(12, 12)
        for _ in range(8):
            line((7.5, 0), (10, 0))
            ctx.rotate(pi/4)
    elif icon == 'moon':
        ctx.arc(12, 12, 9, .04*pi, 1.46*pi)
        ctx.curve_to(6, 11, 13, 18, 21, 13)
        ctx.stroke()
    elif icon == 'logo':
        ctx.rectangle(1, 4, 22, 16)
        ctx.set_line_width(1.4)
        ctx.stroke()
        line((5, 15), (5, 9), (8, 13), (11, 9), (11, 15))
        line((17, 9), (17, 15))
        line((14.5, 13), (17, 15.5), (19.5, 13))
    return photo(surface)


class Hint:
    """Show the action and shortcut on pointer hover or keyboard focus."""
    def __init__(self, widget, label):
        self.widget = widget
        self.label = label
        self.timer = self.popup = None
        for event in ('<Enter>', '<FocusIn>'):
            widget.bind(event, self.schedule)
        for event in ('<Leave>', '<FocusOut>', '<ButtonPress>', '<Unmap>', '<Destroy>'):
            widget.bind(event, self.hide)

    def schedule(self, event):
        self.hide()
        self.timer = self.widget.after(550, self.show)

    def show(self):
        self.timer = None
        w = self.widget
        self.popup = tk.Toplevel(w)
        self.popup.overrideredirect(True)
        ttk.Label(self.popup, text=self.label, padding=(9, 5), style='Hint.TLabel').pack()
        self.popup.update_idletasks()
        x = min(w.winfo_rootx(), w.winfo_screenwidth() - self.popup.winfo_reqwidth() - 4)
        self.popup.geometry(f'+{max(0, x)}+{w.winfo_rooty() + w.winfo_height() + 4}')

    def hide(self, event=None):
        if self.timer:
            self.widget.after_cancel(self.timer)
            self.timer = None
        if self.popup:
            self.popup.destroy()
            self.popup = None


def resolve_link(target, source):
    """Only open web URLs or local Markdown files after an explicit click."""
    try:
        url = urlsplit(target)
        if url.scheme in ('https', 'http') and url.hostname:
            return 'web', target
        if not url.scheme and not url.netloc and url.path and source:
            path = (source.parent / unquote(url.path)).resolve()
            if path.suffix.lower() in SUFFIXES:
                return 'file', path
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def column_widths(natural, budget):
    """Fit short fields first, then share the remaining space among long fields."""
    widths = [0] * len(natural)
    for rank, i in enumerate(sorted(range(len(natural)), key=natural.__getitem__)):
        widths[i] = min(natural[i], budget // (len(natural) - rank))
        budget -= widths[i]
    return widths


def wrap_cell(value, limit, glyph):
    """Yield (offset, text) pairs, breaking long identifiers only when necessary."""
    start = 0
    while start < len(value):
        width = 0
        end = cut = start
        while end < len(value):
            width += glyph(value[end])
            if width > limit and end > start:
                break
            end += 1
            if value[end-1].isspace():
                cut = end
        if end < len(value) and not value[end].isspace() and cut > start:
            end = cut
        yield start, value[start:end].rstrip()
        start = end
        while start < len(value) and value[start].isspace():
            start += 1


def tk_length(value):
    """Text indices on Ubuntu's Tk 8.6 count UTF-16 units."""
    return len(value) if value.isascii() else len(value.encode('utf-16-le')) // 2


class TableLayout:
    """Map rendered text fragments back to logical cells without per-cell Tk calls."""
    def __init__(self, rows, lines):
        self.rows = rows
        self.lines = lines
        self.cells = {}
        self.first_line = self.last_line = None

    def add(self, row, col, line, left, value, start=0, label_for=None):
        # A stacked label is a repeated header, attached to a particular record.
        if self.first_line is None:
            self.first_line = line
        self.last_line = line
        span = (line, left, start, start + len(value))
        self.cells.setdefault((row, col), []).append(span)
        self.lines.setdefault(line, []).append((self, row, col, span, label_for))

    def ranges(self, row, col, low=0, high=None, only=None):
        value = self.rows[row][col]
        for line, left, start, end in self.cells.get((row, col), ()):
            if only is not None and line != only:
                continue
            a = max(start, low)
            b = min(end, high) if high is not None else end
            if a < b:
                x = left + tk_length(value[start:a])
                yield f'{line}.{x}'
                yield f'{line}.{x + tk_length(value[a:b])}'


class DocumentSelection:
    """Keep the visual selection and the clipboard's logical text together."""
    def __init__(self, viewer):
        self.viewer = viewer
        self.text = t = viewer.text
        self.lines = {}
        self.menu = self.scroll_timer = None
        self.forget()
        t.bind('<Button-1>', self.press)
        t.bind('<Control-Button-1>', self.press)
        t.bind('<Shift-Button-1>', self.press)
        t.bind('<Double-Button-1>', lambda e: self.press(e, whole=True))
        t.bind('<Triple-Button-1>', lambda e: self.press(e, whole=True))
        t.bind('<B1-Motion>', self.motion)
        t.bind('<ButtonRelease-1>', self.release)
        # Prevent Tk's linear auto-selection when dragging out of a table.
        t.bind('<B1-Leave>', lambda e: 'break' if self.drag else None)
        t.bind('<Button-3>', self.popup)
        t.bind('<Menu>', self.keyboard_menu)
        t.bind('<Shift-F10>', self.keyboard_menu)
        t.bind('<<Copy>>', self.copy)

    def reset(self):
        self.lines.clear()
        self.forget()
        if self.menu:
            self.menu.destroy()
            self.menu = None

    def forget(self):
        self.stop_drag()
        self.group = self.payload = None

    def hit(self, line, x):
        for hit in reversed(self.lines.get(line, ())):
            if x >= hit[3][1]:
                return hit
        if line in self.lines:
            return self.lines[line][0]

    def point(self, event):
        index = self.text.index(f'@{event.x},{event.y}')
        line, x = map(int, index.split('.'))
        hit = self.hit(line, x)
        box = self.text.bbox(index)
        if box and event.x > box[0] + box[2] / 2:
            next_line, right = map(int, self.text.index(index + '+1c').split('.'))
            if line == next_line:
                x = right
        return hit, line, x

    @staticmethod
    def offset(hit, line, x):
        table, row, col, origin, label_for = hit
        value = table.rows[row][col]
        spans = [origin] if label_for is not None else table.cells[row, col]
        for y, left, start, end in spans:
            if y == line:
                units = max(0, x - left)
                part = value[start:end]
                if not part.isascii():
                    units = len(part.encode('utf-16-le')[:2*units].decode('utf-16-le', 'ignore'))
                return min(start + units, end)
            if y > line:
                return start
        return len(value)

    def paint(self, value, ranges):
        t = self.text
        t.tag_remove('sel', '1.0', 'end')
        if ranges:
            t.tag_add('sel', *ranges)
        self.payload = (value, t.tag_ranges('sel'))

    def selected(self):
        ranges = self.text.tag_ranges('sel')
        if self.payload and self.payload[1] == ranges:
            return self.payload[0]
        self.group = self.payload = None
        return self.text.get(ranges[0], ranges[-1]) if ranges else ''

    def put(self, value):
        if value:
            self.text.clipboard_clear()
            self.text.clipboard_append(value)

    def copy(self, event=None):
        self.put(self.selected())
        return 'break'

    @staticmethod
    def axis(hit, kind):
        _, row, col, _, label_for = hit
        return col if kind == 'column' else (label_for or row)

    def choose(self, hit, kind, anchor=None, add=False):
        table, row, col, span, label_for = hit
        last = self.axis(hit, kind)
        first = last if anchor is None else anchor
        indices = set(range(min(first, last), max(first, last) + 1))
        if add and self.group and self.group[:2] == (table, kind):
            indices.update(self.group[3])
            first = self.group[2]
        self.group = None
        if kind == 'cell':
            only = span[0] if label_for is not None else None
            self.paint(table.rows[row][col], list(table.ranges(row, col, only=only)))
            return
        if kind in ('row', 'column'):
            self.group = table, kind, first, indices
        rows = sorted(indices) if kind == 'row' else range(len(table.rows))
        cols = sorted(indices) if kind == 'column' else range(len(table.rows[0]))
        value = '\n'.join('\t'.join(table.rows[i][j] for j in cols) for i in rows)
        ranges = [pos for i in rows for j in cols for pos in table.ranges(i, j)]
        self.paint(value, ranges)

    def press(self, event, whole=False):
        self.forget()
        hit, line, x = self.point(event)
        if not hit:
            return
        self.text.focus_set()
        self.text.mark_set('insert', f'{line}.{x}')
        if event.state & 4:
            kind = 'column'
        elif event.state & 1:
            kind = 'row'
        else:
            kind = 'cell' if whole else 'text'
        self.drag = hit, kind, self.offset(hit, line, x)
        self.drag_target = hit
        if kind == 'text':
            self.paint('', [])
        else:
            self.choose(hit, kind)
        return 'break'

    def motion(self, event):
        if not self.drag:
            return
        origin, kind, start = self.drag
        if self.scroll_timer:
            self.text.after_cancel(self.scroll_timer)
            self.scroll_timer = None
        if kind in ('row', 'text') and (event.y < 0 or event.y >= self.text.winfo_height()):
            self.scroll_timer = self.text.after(55, self.auto_scroll, event)
        table, row, col, span, label_for = origin
        hit, line, x = self.point(event)
        if kind == 'text':
            low, high = sorted((start, self.offset(origin, line, x)))
            only = span[0] if label_for is not None else None
            self.paint(table.rows[row][col][low:high], list(table.ranges(row, col, low, high, only)))
        elif kind != 'cell':
            if not hit or hit[0] is not table:
                if kind != 'row':
                    return 'break'
                edge = table.first_line if line < table.first_line else table.last_line
                hit = self.hit(edge, x)
            anchor = self.axis(origin, kind)
            if self.axis(hit, kind) != self.axis(self.drag_target, kind):
                self.choose(hit, kind, anchor)
                self.drag_target = hit
        return 'break'

    def auto_scroll(self, event):
        self.scroll_timer = None
        hit, kind, _ = self.drag
        table, row, col, *_ = hit
        up = event.y < 0
        if kind == 'row':
            limit = table.first_line if up else table.last_line
        else:
            limit = table.cells[row, col][0 if up else -1][0]
        visible = int(self.text.index(f'@0,{event.y}').split('.')[0])
        if (up and visible >= limit) or (not up and visible <= limit):
            before = self.text.yview()
            self.text.yview_scroll(-1 if up else 1, 'units')
            if self.text.yview() != before:
                self.motion(event)

    def stop_drag(self):
        if self.scroll_timer:
            self.text.after_cancel(self.scroll_timer)
            self.scroll_timer = None
        self.drag = self.drag_target = None

    def release(self, event):
        if self.drag:
            self.stop_drag()
            return 'break'

    def keyboard_menu(self, event):
        box = self.text.bbox('insert')
        x, y = box[:2] if box else (12, 12)
        return self.show_menu(x, y)

    def popup(self, event):
        return self.show_menu(event.x, event.y)

    def show_menu(self, x, y):
        t = self.text
        t.focus_set()
        index = t.index(f'@{x},{y}')
        hit = self.hit(*map(int, index.split('.')))
        selected = self.selected()
        link = next((self.viewer.link_targets[tag] for tag in t.tag_names(index)
                     if tag in self.viewer.link_targets), None)
        if self.menu:
            self.menu.destroy()
        p = THEMES[self.viewer.theme]
        menu = self.menu = tk.Menu(t, tearoff=False, borderwidth=1, activeborderwidth=3, relief="solid",
                                   font=(self.viewer.body_family, 11), background=p['chrome'],
                                   foreground=p['text'], activebackground=p['selection'],
                                   activeforeground=p['selection_text'], disabledforeground=p['disabled'])

        def item(label, command, shortcut=''):
            menu.add_command(label=label, command=command, accelerator=shortcut)

        if selected:
            item('Copy', lambda: self.put(selected), 'Ctrl+C')
            if len(selected) <= 512 and not any(c in selected for c in '\n\t'):
                item('Find selection', lambda: self.find(selected))
            menu.add_separator()
        if link:
            item('Open link', lambda: self.viewer.follow_link(link))
            item('Copy link address', lambda: self.put(link))
            menu.add_separator()
        if hit:
            table, row, col, *_ = hit
            if table.rows[row][col]:
                item('Copy cell', lambda: self.put(table.rows[row][col]))
            if len(table.rows) > 1:
                item('Copy column values', lambda: self.put('\n'.join(r[col] for r in table.rows[1:])))
            item('Select cell', lambda: self.choose(hit, 'cell'), 'Double-click')
            item('Select row', lambda: self.choose(hit, 'row'), 'Shift+drag')
            item('Select column', lambda: self.choose(hit, 'column'), 'Ctrl+drag')
            item('Select table', lambda: self.choose(hit, 'table'))
            if self.group and self.group[0] is table:
                _, kind, first, indices = self.group
                if self.axis(hit, kind) not in indices:
                    item('Add ' + kind, lambda: self.choose(hit, kind, add=True))
                item(f'Extend {kind}s to here', lambda: self.choose(hit, kind, first))
            menu.add_separator()
        item('Select all', self.viewer.select_all, 'Ctrl+A')
        item('Find…', self.viewer.show_find, 'Ctrl+F')
        menu.add_separator()
        mode = 'raw' if self.viewer.mode == 'rendered' else 'rendered'
        item('Show raw Markdown' if mode == 'raw' else 'Show rendered Markdown',
             lambda: self.viewer.set_mode(mode), 'Ctrl+E')
        if hit:
            item('Turn wrapping ' + ('off' if self.viewer.wrap_tables else 'on'),
                 self.viewer.toggle_wrap, 'Alt+Z')
        # On X11 Tk keeps the grab until the user picks an item or dismisses
        # the popup. Releasing it here would leave outside clicks unhandled.
        menu.tk_popup(t.winfo_rootx()+x, t.winfo_rooty()+y)
        return 'break'

    def find(self, value):
        self.viewer.query.set(value)
        self.viewer.show_find()


class HorizontalBlock:
    """Pan a run of unwrapped lines without moving the rest of the document.

    Keep the rows in the main Text buffer for selection, search and copying.
    A dedicated margin tag changes only where these lines are painted.
    """
    def __init__(self, text, start, inset=0):
        self.text = text
        self.first = int(start.split('.')[0])
        self.stop = int(text.index('end-1c').split('.')[0])
        self.tag = f'pan_{self.first}'
        self.offset = 0
        self.position = 0.0
        self.inset = inset
        self.width = self.viewport = 0
        text.tag_add(self.tag, start, 'end-1c')
        # Embed the track in the blank line following the block. Its position
        # stays in the document even when the contents fit and the bar hides.
        self.track = ttk.Frame(text, style='Page.TFrame', width=1, height=1, cursor='hand2')
        self.track.pack_propagate(False)
        self.bar = ttk.Scrollbar(self.track, orient='horizontal', command=self.scroll,
                                 style='Block.Horizontal.TScrollbar', cursor='hand2')
        text.window_create('end-1c', window=self.track)
        self.measure()

    def destroy(self):
        self.track.destroy()
        self.text.tag_delete(self.tag)

    def pixels(self, line, index):
        # Tk counts actual glyph widths, including fallback fonts and tabs.
        return int(self.text.tk.call(self.text, 'count', '-xpixels', f'{line}.0', index))

    def measure(self):
        self.text.tag_configure(self.tag, lmargin1=self.inset, lmargin2=self.inset)
        self.width = max(self.pixels(i, f'{i}.end') for i in range(self.first, self.stop))

    def resize(self, viewport):
        self.viewport = viewport
        if self.width > viewport:
            self.track.configure(width=viewport, height=self.bar.winfo_reqheight())
            self.bar.pack(fill='both', expand=True)
        else:
            self.bar.pack_forget()
            self.track.configure(width=1, height=1)
        self.move(self.position * (self.width - self.viewport))

    def move(self, offset):
        limit = self.width - self.viewport
        self.offset = max(0, min(round(offset), limit))
        self.position = self.offset / limit if limit > 0 else 0.0
        margin = self.inset - self.offset
        self.text.tag_configure(self.tag, lmargin1=margin, lmargin2=margin)
        if self.width > self.viewport:
            self.bar.set(self.offset / self.width, (self.offset + self.viewport) / self.width)

    def scroll(self, command, amount, unit=None):
        if command == 'moveto':
            self.move(float(amount) * self.width)
        else:
            step = self.viewport * .85 if unit == 'pages' else 48
            self.move(self.offset + int(amount) * step)

    def reveal(self, start, end):
        line = int(start.split('.')[0])
        # Measure from the original left edge. Tk reports unsigned pixel
        # distances for matches that have scrolled off the left side.
        self.text.tag_configure(self.tag, lmargin1=self.inset, lmargin2=self.inset)
        left = self.pixels(line, start)
        right = self.pixels(line, end)
        offset = self.offset
        if left < offset or right > offset + self.viewport:
            offset = left - max(0, (self.viewport - (right - left)) / 2)
        self.move(offset)


class Viewer(ttk.Frame):
    def __init__(self, root, theme='dark', mode='rendered'):
        super().__init__(root)
        self.root, self.path = root, None
        self.style = ttk.Style(root)
        self.style.theme_use('clam')
        families = set(font.families())
        self.body_family = 'Ubuntu Sans' if 'Ubuntu Sans' in families else font.nametofont('TkDefaultFont').actual('family')
        self.mono_family = 'Ubuntu Mono' if 'Ubuntu Mono' in families else font.nametofont('TkFixedFont').actual('family')
        self.zoom = self.link_count = 0
        self.fonts, self.font_sizes, self.link_targets = {}, {}, {}
        self.source, self.mode = None, mode
        self.headings, self.blocks = [], []
        self.outline_preference = None
        self.wrap_tables = True
        self.has_tables = False
        self.reflow_timer = None
        self.layout_width = 0
        self.wrapped_cells, self.column_tags = [], []
        self.glyph_widths = {}
        self.table_cache = {}
        self.toolbar_layout = None
        self.theme_images = {}
        self.finding = False
        self.search_timer = None
        self.matches = []
        self.current = -1
        self.icons = {}
        self.pack(fill='both', expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.create_toolbar()
        ttk.Frame(self, style='Rule.TFrame', height=1).grid(row=1, column=0, sticky='ew')
        self.create_search()
        self.content = ttk.Frame(self, style='Page.TFrame')
        self.content.grid(row=3, column=0, sticky='nsew')
        self.content.columnconfigure(2, weight=1)
        self.content.rowconfigure(0, weight=1)
        self.create_outline()
        self.text = tk.Text(self.content, wrap='word', borderwidth=0, highlightthickness=0,
                            padx=8, pady=24, cursor='xterm', exportselection=False,
                            width=1, height=1, state='disabled', takefocus=True)
        self.selection = DocumentSelection(self)
        self.text.grid(row=0, column=2, sticky='nsew')
        self.ybar = ttk.Scrollbar(self.content, orient='vertical', command=self.text.yview)
        self.ybar.grid(row=0, column=3, sticky='ns')
        self.horizontal_blocks = {}
        self.text.configure(yscrollcommand=self.scroll_y, xscrollcommand=self.keep_page_aligned)
        for event in ('<Shift-Button-4>', '<Shift-Button-5>', '<Shift-MouseWheel>'):
            self.text.bind(event, self.pan_block)
        self.text.bind('<Configure>', self.resize_page)
        self.content.bind('<Configure>', self.resize)
        self.create_welcome()
        ttk.Frame(self, style='Rule.TFrame', height=1).grid(row=4, column=0, sticky='ew')
        status = ttk.Frame(self, padding=(16, 7))
        status.grid(row=5, column=0, sticky='ew')
        self.stats = ttk.Label(status, style='Small.TLabel')
        self.stats.pack(side='right')
        self.filename = ttk.Label(status, text=APP, style='Small.TLabel', anchor='w')
        self.filename.pack(side='left', fill='x', expand=True)
        self.apply_theme(theme)
        self.configure_tags()
        self.update_controls()
        self.bind_keys()

    def button(self, parent, label, command, hint, icon=None, style='Flat', side='left'):
        button = ttk.Button(parent, text=label, command=command, style=style+'.TButton',
                            compound='left' if label else 'image')
        button.pack(side=side, padx=2)
        if icon:
            self.icons[button] = icon
        Hint(button, hint)
        return button

    def create_toolbar(self):
        bar = ttk.Frame(self, padding=(12, 10))
        bar.grid(row=0, column=0, sticky='ew')
        bar.columnconfigure((0, 2), weight=1, uniform='side')
        left, middle, right = [ttk.Frame(bar) for _ in range(3)]
        left.grid(row=0, column=0, sticky='w')
        middle.grid(row=0, column=1)
        right.grid(row=0, column=2, sticky='e')
        self.outline_button = self.button(left, '', self.toggle_outline, 'Outline   Ctrl+B', 'outline')
        self.open_button = self.button(left, ' Open', self.choose_file, 'Open file   Ctrl+O', 'open', 'Soft')
        self.reload_button = self.button(left, '', self.safe_reload, 'Reload   Ctrl+R', 'reload')
        self.wrap_button = self.button(left, ' Wrap', self.toggle_wrap, 'Wrap table cells   Alt+Z', 'wrap')
        self.mode_buttons = {}
        for mode, caption, key in [('rendered', ' Rendered', '1'), ('raw', ' Raw', '2')]:
            self.mode_buttons[mode] = self.button(middle, caption, lambda m=mode: self.set_mode(m),
                                                    caption.strip()+'   Ctrl+'+key, mode)
        self.theme_button = self.button(right, '', self.toggle_theme, 'Switch theme   Ctrl+T', 'sun')
        self.find_button = self.button(right, '', self.show_find, 'Find   Ctrl+F', 'find')
        self.zoom_bar = ttk.Frame(right)
        self.zoom_bar.pack(side='left', padx=(6, 0))
        self.button(self.zoom_bar, '−', lambda: self.change_zoom(-1), 'Zoom out   Ctrl+−')
        self.zoom_button = self.button(self.zoom_bar, '100%', lambda: self.change_zoom(-self.zoom),
                                       'Reset zoom   Ctrl+0')
        self.button(self.zoom_bar, '+', lambda: self.change_zoom(1), 'Zoom in   Ctrl++')

    def create_welcome(self):
        self.welcome = ttk.Frame(self.content, style='Page.TFrame')
        self.welcome.grid(row=0, column=2, columnspan=2, sticky='nsew')
        panel = ttk.Frame(self.welcome, style='Page.TFrame')
        panel.place(relx=.5, rely=.47, anchor='center')
        self.logo = ttk.Label(panel, style='Page.TLabel')
        self.logo.pack()
        ttk.Label(panel, text=APP, style='Title.TLabel').pack(pady=(6, 8))
        ttk.Label(panel, text='Open a Markdown file to start reading.', style='Page.TLabel').pack()
        actions = ttk.Frame(panel, style='Page.TFrame')
        actions.pack(pady=(22, 14))
        self.button(actions, 'Open file…', self.choose_file, 'Open file   Ctrl+O', style='Primary')
        self.button(actions, 'Try an example', self.example, 'Open the bundled example', style='Soft')
        ttk.Label(panel, text='Ctrl+E switches between Rendered and Raw', style='Page.TLabel').pack()

    def example(self):
        local = Path(__file__).resolve()
        path = Path('/usr/share/doc/mdview/example.md') if local == Path('/usr/bin/mdview') else local.with_name('example.md')
        self.safe_open(path)

    def create_search(self):
        self.search_bar = ttk.Frame(self, padding=(12, 5))
        self.search_bar.grid(row=2, column=0, sticky='ew')
        self.search_bar.grid_remove()
        ttk.Label(self.search_bar, text='Find').pack(side='left', padx=(4, 10))
        self.query = tk.StringVar()
        self.entry = ttk.Entry(self.search_bar, textvariable=self.query, width=12)
        self.entry.pack(side='left', fill='x', expand=True, padx=(0, 8))
        self.counter = ttk.Label(self.search_bar, style='Small.TLabel')
        self.counter.pack(side='left', padx=6)
        self.button(self.search_bar, '↑', lambda: self.next_match(-1), 'Previous   Shift+Enter')
        self.button(self.search_bar, '↓', self.next_match, 'Next   Enter')
        self.button(self.search_bar, '×', self.hide_find, 'Close   Esc')
        self.query.trace_add('write', self.schedule_find)
        self.entry.bind('<Return>', lambda e: self.next_match())
        self.entry.bind('<Shift-Return>', lambda e: self.next_match(-1))

    def create_outline(self):
        self.sidebar = ttk.Frame(self.content, padding=(10, 22, 10, 8))
        self.divider = ttk.Frame(self.content, style='Rule.TFrame', width=1)
        ttk.Label(self.sidebar, text='Outline', style='Section.TLabel').pack(anchor='w', padx=10, pady=(0, 12))
        self.outline = tk.Text(self.sidebar, width=27, height=1, borderwidth=0, highlightthickness=1,
                               wrap='word', state='disabled', cursor='hand2', takefocus=True,
                               font=(self.body_family, 11), spacing1=7, spacing2=2, spacing3=7)
        self.outline.pack(fill='both', expand=True)
        self.outline.bind('<Button-1>', self.click_heading)
        self.outline.bind('<Up>', lambda e: self.step_heading(-1))
        self.outline.bind('<Down>', lambda e: self.step_heading(1))
        self.outline.bind('<Return>', lambda e: self.text.focus_set())
        self.outline.bind('<Tab>', lambda e: self.focus_document())
        self.heading_index = -1
        for level in range(6):
            margin = 10 + level * 12
            self.outline.tag_configure(f'level{level}', lmargin1=margin, lmargin2=margin, rmargin=6)

    def focus_document(self):
        self.text.focus_set()
        return 'break'

    def fill_outline(self):
        self.heading_index = -1
        self.outline.configure(state='normal')
        self.outline.delete('1.0', 'end')
        if self.headings:
            base = min(level for level, _, _ in self.headings)
            for level, _, title in self.headings:
                self.outline.insert('end', title + '\n', f'level{level-base}')
        self.outline.configure(state='disabled')

    def click_heading(self, event):
        index = int(self.outline.index(f'@{event.x},{event.y}').split('.')[0]) - 1
        if index < len(self.headings):
            self.go_heading(index)
        return 'break'

    def step_heading(self, step):
        self.go_heading(max(0, min(self.heading_index + step, len(self.headings)-1)))
        return 'break'

    def highlight_heading(self, index):
        if self.heading_index != index:
            self.heading_index = index
            self.outline.tag_remove('active', '1.0', 'end')
            if index >= 0:
                self.outline.tag_add('active', f'{index+1}.0', f'{index+2}.0')
                self.outline.see(f'{index+1}.0')

    def scroll_y(self, first, last):
        self.ybar.set(first, last)
        if self.headings and self.sidebar.winfo_manager():
            line = int(self.text.index('@0,0').split('.')[0])
            index = bisect_right(self.headings, line, key=lambda h: int(h[1].split('.')[0])) - 1
            # A short final section cannot always scroll to the top.
            if float(last) >= 1:
                if self.heading_index >= 0 and self.text.dlineinfo(self.headings[self.heading_index][1]):
                    return
                if float(first) > 0:
                    index = len(self.headings) - 1
            self.highlight_heading(index)

    def bind_keys(self):
        actions = {'o': self.choose_file, 'r': self.safe_reload, 'q': self.root.destroy,
                   'equal': lambda: self.change_zoom(1), 'plus': lambda: self.change_zoom(1),
                   'minus': lambda: self.change_zoom(-1), '0': lambda: self.change_zoom(-self.zoom),
                   't': self.toggle_theme, 'b': self.toggle_outline, 'f': self.show_find,
                   '1': lambda: self.set_mode('rendered'), '2': lambda: self.set_mode('raw'),
                   'e': lambda: self.set_mode('raw' if self.mode == 'rendered' else 'rendered')}
        for key, action in actions.items():
            # Consume shortcuts before Tk's Text/Entry class bindings (Ctrl+E
            # otherwise moves the insertion caret and scrolls to the end).
            def invoke(event, fn=action):
                fn()
                return 'break'
            for widget in (self.root, self.text, self.entry, self.outline):
                widget.bind(f'<Control-Key-{key}>', invoke)
        self.root.bind('<Alt-z>', lambda e: self.toggle_wrap())
        self.root.bind('<Escape>', lambda e: self.hide_find())
        self.root.bind('<F3>', lambda e: self.next_match())
        self.root.bind('<Shift-F3>', lambda e: self.next_match(-1))
        self.text.bind('<Control-a>', self.select_all)
        self.text.tag_bind('link', '<Button-1>', self.click_link)
        self.text.tag_bind('link', '<Enter>', lambda e: self.text.configure(cursor='hand2'))
        self.text.tag_bind('link', '<Leave>', lambda e: self.text.configure(cursor='xterm'))

    def keep_page_aligned(self, first, last):
        # Text can still auto-pan during a selection drag or a search.
        if float(first) > 0:
            self.text.xview_moveto(0)

    def block_at(self, index):
        for tag in self.text.tag_names(index):
            if tag in self.horizontal_blocks:
                return self.horizontal_blocks[tag]
        return None

    def pan_block(self, event):
        block = self.block_at(f'@{event.x},{event.y}')
        if block:
            direction = -1 if event.num == 4 or (event.num != 5 and event.delta > 0) else 1
            block.scroll('scroll', direction, 'units')
        return 'break'

    def finish_block(self, start, inset=0):
        block = HorizontalBlock(self.text, start, inset)
        self.horizontal_blocks[block.tag] = block
        self.insert('\n')

    def resize(self, event=None):
        width = self.content.winfo_width()
        layout = (width < 580, width < 680, width < 740, width < 910)
        if self.toolbar_layout == layout:
            return
        self.toolbar_layout = layout
        if width < 740:
            self.zoom_bar.pack_forget()
        elif not self.zoom_bar.winfo_manager():
            self.zoom_bar.pack(side='left', padx=(6, 0))
        self.open_button.configure(text='' if width < 580 else ' Open',
                                   compound='image' if width < 580 else 'left')
        self.wrap_button.configure(text='' if width < 680 else ' Wrap',
                                   compound='image' if width < 680 else 'left')
        for button in (self.open_button, self.reload_button, self.outline_button, self.wrap_button):
            button.configure(padding=(4 if width < 580 else 9, 7))
        self.synchronize_outline()

    def toggle_wrap(self):
        if self.mode == 'rendered' and self.has_tables:
            self.wrap_tables = not self.wrap_tables
            self.update_controls()
            self.reflow()

    def viewport(self):
        return self.text.winfo_width() - 2 * int(self.text.cget('padx'))

    def reflow(self):
        if self.mode != 'rendered' or not self.has_tables:
            return
        line = self.source_line()
        current = self.current
        self.draw(reflowing=True)
        self.restore_line(line)
        if self.finding and 0 <= current < len(self.matches):
            self.current = current - 1
            self.next_match()

    def resize_page(self, event=None):
        viewport = self.viewport()
        if viewport <= 0:
            return
        for block in self.horizontal_blocks.values():
            block.resize(viewport)
        if self.reflow_timer:
            self.after_cancel(self.reflow_timer)
            self.reflow_timer = None
        if (self.mode == 'rendered' and self.has_tables and self.wrap_tables
                and viewport != self.layout_width):
            if self.min_width <= viewport <= self.max_width:
                self.layout_width = viewport
            else:
                self.reflow_timer = self.after(45, self.reflow)

    def toggle_outline(self):
        if self.headings:
            self.outline_preference = not bool(self.sidebar.winfo_manager())
            self.synchronize_outline()

    def synchronize_outline(self):
        visible = self.outline_preference
        if visible is None:
            visible = self.content.winfo_width() >= 910 and len(self.headings) > 1
        if visible and self.headings:
            self.sidebar.grid(row=0, column=0, rowspan=2, sticky='nsew')
            self.divider.grid(row=0, column=1, rowspan=2, sticky='ns')
        else:
            self.sidebar.grid_remove()
            self.divider.grid_remove()
        self.outline_button.configure(style='Active.TButton' if visible and self.headings else 'Flat.TButton')
        self.refresh_icons()

    def go_heading(self, index):
        self.highlight_heading(index)
        self.text.yview(self.headings[index][1])
        self.text.xview_moveto(0)

    def update_controls(self):
        for mode, button in self.mode_buttons.items():
            button.configure(style='Active.TButton' if self.mode == mode else 'Flat.TButton')
        self.wrap_button.configure(style='Active.TButton' if self.wrap_tables else 'Flat.TButton')
        for button, enabled, neighbor in ((self.wrap_button, self.has_tables and self.mode == 'rendered', None),
                                          (self.reload_button, self.path, self.wrap_button),
                                          (self.find_button, self.source is not None, self.zoom_bar),
                                          (self.outline_button, self.headings, self.open_button)):
            if not enabled:
                button.pack_forget()
            elif not button.winfo_manager():
                options = {'before': neighbor} if neighbor and neighbor.winfo_manager() else {}
                button.pack(side='left', padx=2, **options)
        self.synchronize_outline()

    def toggle_theme(self):
        self.apply_theme('light' if self.theme == 'dark' else 'dark')

    def refresh_icons(self):
        for button, symbol in self.icons.items():
            tint = 'link' if str(button.cget('style')) == 'Active.TButton' else 'text'
            button.configure(image=self.symbols[symbol, tint])

    def style_buttons(self, p):
        # The clam theme keeps Tk keyboard navigation and native button bindings.
        if self.theme not in self.theme_images:
            tiles = {key: button_tile(p[key]) for key in
                     ('chrome', 'hover', 'button', 'active', 'link', 'selection')}
            names = set(self.icons.values()) | {'moon', 'sun'}
            symbols = {(name, key): artwork(18, p[key], name)
                       for name in names for key in ('text', 'link')}
            self.theme_images[self.theme] = tiles, symbols, artwork(62, p['link'], 'logo')
        tiles, self.symbols, self.logo_image = self.theme_images[self.theme]
        if not hasattr(self.root, 'tiles'):
            # ttk keeps these image names for the lifetime of the Tk root.
            self.root.tiles = {key: img.copy() for key, img in tiles.items()}
            for name, key, hover in [('Flat', 'chrome', 'hover'), ('Soft', 'button', 'hover'),
                                     ('Active', 'active', 'active'), ('Primary', 'link', 'link')]:
                name += '.TButton'
                element = name + '.surface'
                self.style.element_create(element, 'image', self.root.tiles[key],
                                          ('pressed', self.root.tiles['selection']),
                                          ('active', self.root.tiles[hover]), border=8, padding=0, width=18, height=18, sticky='nsew')
                self.style.layout(name, [(element, {'sticky': 'nsew', 'children': [
                    ('Button.focus', {'sticky': 'nsew', 'children': [
                        ('Button.padding', {'sticky': 'nsew', 'children': [
                            ('Button.label', {'sticky': 'nsew'})]})]})]})])
        else:
            for key, tile in self.root.tiles.items():
                img = tiles[key]
                tile.tk.call(str(tile), 'copy', str(img), '-compositingrule', 'set')
        self.style.configure('TButton', font=(self.body_family, 10, 'bold'), width=0,
                             padding=(9, 7), anchor='center', borderwidth=0)
        self.style.map('TButton', foreground=[('disabled', p['disabled']), ('pressed', p['selection_text'])])
        self.style.configure('Active.TButton', foreground=p['link'])
        self.style.configure('Primary.TButton', foreground=p['page'], padding=(16, 9))
        self.icons[self.theme_button] = 'sun' if self.theme == 'dark' else 'moon'
        self.logo.configure(image=self.logo_image)
        self.root.iconphoto(True, self.logo_image)
        self.refresh_icons()

    def apply_theme(self, theme):
        self.theme = theme
        p = THEMES[theme]
        self.root.configure(background=p['chrome'])
        self.style.configure('.', background=p['chrome'], foreground=p['text'],
                             bordercolor=p['border'], lightcolor=p['border'], darkcolor=p['border'],
                             troughcolor=p['page'], selectbackground=p['selection'],
                             selectforeground=p['selection_text'], focuscolor=p['link'])
        self.style.configure('TFrame', background=p['chrome'])
        self.style.configure('TLabel', background=p['chrome'], foreground=p['text'], font=(self.body_family, 11))
        self.style.configure('Page.TFrame', background=p['page'])
        self.style.configure('Page.TLabel', background=p['page'], foreground=p['muted'])
        self.style.configure('Title.TLabel', background=p['page'], foreground=p['heading'], font=(self.body_family, 24, 'bold'))
        self.style.configure('Small.TLabel', foreground=p['muted'], font=(self.body_family, 10))
        self.style.configure('Section.TLabel', foreground=p['heading'], font=(self.body_family, 11, 'bold'))
        self.style.configure('Hint.TLabel', background=p['button'], foreground=p['heading'], font=(self.body_family, 10))
        self.style_buttons(p)
        self.outline.tag_configure('active', background=p['active'], foreground=p['link'])
        self.outline.configure(background=p['chrome'], foreground=p['muted'], highlightbackground=p['chrome'],
                               highlightcolor=p['link'], selectbackground=p['active'], selectforeground=p['link'])
        self.style.configure('Rule.TFrame', background=p['border'])
        for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
            self.style.configure(name, background=p['border'], troughcolor=p['page'],
                                 arrowcolor=p['muted'], gripcount=0, arrowsize=11, borderwidth=0)
            self.style.map(name, background=[('active', p['muted'])])
        self.style.configure('Block.Horizontal.TScrollbar', arrowsize=15, background=p['muted'],
                             troughcolor=p['table_head'], arrowcolor=p['page'], borderwidth=0)
        self.style.map('Block.Horizontal.TScrollbar', background=[('active', p['link'])])
        self.style.configure('TEntry', fieldbackground=p['page'], insertcolor=p['text'], padding=5)
        self.style.configure('TCombobox', fieldbackground=p['page'], arrowcolor=p['text'])
        self.style.map('TCombobox', fieldbackground=[('readonly', p['page'])],
                       foreground=[('readonly', p['text'])])
        # Classic Tk widgets used by Linux's file chooser and error dialogs.
        for option, color in [('background', p['chrome']), ('foreground', p['text']),
                              ('activeBackground', p['hover']), ('activeForeground', p['text']),
                              ('selectBackground', p['selection']), ('selectForeground', p['selection_text']),
                              ('insertBackground', p['text']), ('highlightBackground', p['chrome']),
                              ('highlightColor', p['link']), ('disabledForeground', p['disabled'])]:
            self.root.option_add('*' + option, color, 'interactive')
        self.text.configure(background=p['page'], foreground=p['text'],
                            selectbackground=p['selection'], selectforeground=p['selection_text'],
                            inactiveselectbackground=p['selection'], insertbackground=p['text'])
        for tag, colors in {
            'code': {'background': p['code'], 'foreground': p['code_text']},
            'inline_code': {'background': p['inline'], 'foreground': p['code_text']},
            'table': {'background': p['table']},
            'table_head': {'background': p['table_head']},
            'table_alt': {'background': p['chrome']},
            'field_name': {'foreground': p['link']},
            'quote': {'foreground': p['quote']},
            'link': {'foreground': p['link']},
            'muted': {'foreground': p['muted']},
            'rule': {'foreground': p['rule']},
        }.items():
            self.text.tag_configure(tag, **colors)
        for tag, fg, bg in [("match", "heading", "hit"), ("current", "page", "link")]:
            self.text.tag_configure(tag, foreground=p[fg], background=p[bg])
        for level in range(1, 7):
            self.text.tag_configure(f'h{level}', foreground=p['heading'])
        self.text.tag_configure("source_code", background=p["code"])
        self.text.tag_configure("accent", foreground=p["link"])
        self.text.tag_configure("source_heading", foreground=p["link"])
        self.text.tag_raise('sel')

    def font_tag(self, role, style):
        # Loading a Tk font can be expensive. Most documents use only a
        # handful of the 28 possible heading and emphasis combinations.
        name = 'font_' + role + style
        if name not in self.fonts:
            sizes = {'body': 12, 'h1': 26, 'h2': 21, 'h3': 17, 'h4': 15, 'h5': 13, 'h6': 12}
            self.font_sizes[name] = sizes[role]
            self.fonts[name] = font.Font(family=self.body_family, size=max(7, sizes[role] + self.zoom),
                                         weight='bold' if role != 'body' or 'b' in style else 'normal',
                                         slant='italic' if 'i' in style else 'roman')
            self.text.tag_configure(name, font=self.fonts[name])
            self.text.tag_lower(name)
        return name

    def configure_tags(self):
        for name, size in self.font_sizes.items():
            self.fonts[name].configure(size=max(7, size + self.zoom))
        self.font_tag('body', '')
        for name, weight in [('mono', 'normal'), ('mono_b', 'bold')]:
            settings = dict(family=self.mono_family, size=max(7, 12 + self.zoom), weight=weight)
            if name in self.fonts:
                self.fonts[name].configure(**settings)
            else:
                self.fonts[name] = font.Font(**settings)
        self.text.configure(font=self.fonts['font_body'], spacing1=2, spacing2=5, spacing3=3)
        self.text.tag_configure('code', font=self.fonts['mono'], wrap='none', lmargin1=12, lmargin2=12)
        self.text.tag_configure('inline_code', font=self.fonts['mono'])
        self.text.tag_configure('table', font=self.fonts['mono'], wrap='none')
        self.text.tag_configure('table_head', font=self.fonts['mono_b'])
        self.text.tag_configure('field_name', font=self.fonts['mono_b'])
        self.text.tag_configure('link', underline=True)
        self.text.tag_configure('source', font=self.fonts['mono'], wrap='char', spacing1=1, spacing3=2)
        self.text.tag_configure('source_heading', font=self.fonts['mono_b'])
        self.text.tag_configure('checkbox', font=('DejaVu Sans', 12 + self.zoom))
        self.text.tag_configure('gap', font=(self.body_family, 4), spacing1=0, spacing3=0)
        for level in range(1, 7):
            self.text.tag_configure(f'h{level}', spacing1=5, spacing3=6)
        self.text.tag_configure('strike', overstrike=True)
        for tag in ('code', 'inline_code', 'table', 'table_alt', 'table_head', 'field_name', 'quote', 'link', 'strike', 'muted', 'rule'):
            self.text.tag_raise(tag)
        for tag in ('source_heading', 'match', 'current', 'sel'):
            self.text.tag_raise(tag)

    def change_zoom(self, amount):
        zoom = max(-5, min(12, self.zoom + amount))
        if zoom == self.zoom:
            return
        self.zoom = zoom
        self.glyph_widths.clear()
        self.table_cache.clear()
        self.configure_tags()
        for block in self.horizontal_blocks.values():
            block.measure()
        self.zoom_button.configure(text=f'{round((12+self.zoom)/12*100)}%')
        if self.wrap_tables and self.has_tables and self.mode == 'rendered':
            self.reflow()
        else:
            self.resize_page()

    def select_all(self, _event=None):
        self.selection.forget()
        self.text.tag_add('sel', '1.0', 'end-1c')
        return 'break'

    def show_find(self):
        if self.source is None:
            return
        self.finding = True
        self.search_bar.grid()
        self.entry.focus_set()
        self.entry.selection_range(0, 'end')
        self.find_all()

    def hide_find(self):
        if self.finding:
            self.finding = False
            self.search_bar.grid_remove()
            self.find_all()
            self.text.focus_set()

    def schedule_find(self, *_):
        if self.search_timer:
            self.after_cancel(self.search_timer)
        self.search_timer = self.after(130, self.find_all)

    def destroy(self):
        self.selection.reset()
        if self.reflow_timer:
            self.after_cancel(self.reflow_timer)
        if self.search_timer:
            self.after_cancel(self.search_timer)
        super().destroy()

    def find_all(self, jump=True):
        if self.search_timer:
            self.after_cancel(self.search_timer)
            self.search_timer = None
        for tag in ('match', 'current'):
            self.text.tag_remove(tag, '1.0', 'end')
        self.matches = []
        self.current = -1
        self.counter.configure(text='')
        needle = self.query.get()
        if not self.finding or not needle:
            return
        # Tcl reports offsets in Tk's own character units, including non-BMP text.
        t = self.text
        indices = t.tk.call(str(t), 'search', '-all', '-nocase', '-exact', '--', needle, '1.0', 'end-1c')
        length = t.tk.call('string', 'length', needle)
        self.matches = [(str(i), f'{i}+{length}c') for i in indices]
        split = list(self.split_matches(needle))
        if split:
            self.matches.extend(split)
            self.matches.sort(key=lambda pair: tuple(map(int, pair[0].split('.'))))
        for start in range(0, len(self.matches), 500):
            ranges = self.matches[start:start+500]
            t.tag_add('match', *(i for pair in ranges for i in pair))
        if not self.matches:
            self.counter.configure(text='No matches')
        elif jump:
            self.next_match()
        else:
            self.counter.configure(text=f'{len(self.matches)} found')

    def next_match(self, step=1):
        if self.search_timer:
            self.find_all(jump=False)
        if not self.finding:
            self.show_find()
        elif self.matches:
            if self.current >= 0:
                self.text.tag_remove('current', '1.0', 'end')
            elif step < 0:
                self.current = 0
            self.current = (self.current + step) % len(self.matches)
            pair = self.matches[self.current]
            self.text.tag_add('current', *pair)
            block = self.block_at(pair[0])
            if block:
                block.reveal(*pair)
            self.text.see(pair[0])
            self.counter.configure(text=f'{self.current+1} of {len(self.matches)}')

    def choose_file(self):
        # A strict snap's HOME is its private data directory. Start where
        # the user's documents live, while retaining Tk's last folder later.
        options = {}
        if not getattr(self, '_picked_file', False) and os.environ.get('SNAP_REAL_HOME'):
            options['initialdir'] = os.environ['SNAP_REAL_HOME']
        name = filedialog.askopenfilename(parent=self.root, title='Open Markdown', **options,
            filetypes=[('Markdown files', '*.md *.markdown *.mdown *.mkd *.mkdn'), ('All files', '*')])
        if name:
            self._picked_file = True
            self.safe_open(Path(name))

    def safe_open(self, path):
        try:
            self.open_path(path)
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            messagebox.showerror(APP, f'Cannot open file:\n{exc}', parent=self.root)

    def open_path(self, path):
        path = Path(path).expanduser().resolve()
        source = path.read_text(encoding='utf-8-sig')
        self.render(source)
        self.path = path
        self.root.title(f'{path.name} — {APP}')
        self.filename.configure(text=path.name)
        self.update_controls()

    def reload(self):
        if self.path:
            position = self.source_line()
            self.open_path(self.path)
            self.restore_line(position)

    def safe_reload(self):
        try:
            self.reload()
        except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
            messagebox.showerror(APP, f'Cannot reload file:\n{exc}', parent=self.root)

    def follow_link(self, target):
        result = resolve_link(target, self.path)
        if result:
            kind, value = result
            if kind == 'file':
                self.safe_open(value)
            else:
                webbrowser.open(value)

    def make_link(self, target):
        self.link_count += 1
        name = f'url_{self.link_count}'
        self.link_targets[name] = target
        return name

    def click_link(self, event):
        for name in self.text.tag_names(f'@{event.x},{event.y}'):
            if name in self.link_targets:
                self.follow_link(self.link_targets[name])
                break

    def insert(self, value, *tags):
        self.text.insert('end-1c', value, tags)

    def inline(self, children, role='body', extra=(), task=False):
        bold = italic = strike = 0
        link = None
        for index, token in enumerate(children or []):
            kind = token.type
            if kind == 'strong_open': bold += 1
            elif kind == 'strong_close': bold -= 1
            elif kind == 'em_open': italic += 1
            elif kind == 'em_close': italic -= 1
            elif kind == 's_open': strike += 1
            elif kind == 's_close': strike -= 1
            elif kind == 'link_open': link = self.make_link(token.attrGet('href') or '')
            elif kind == 'link_close': link = None
            else:
                style = ('_' + ('b' if bold else '') + ('i' if italic else '')) if bold or italic else ''
                tags = [*extra, self.font_tag(role, style)]
                if strike: tags.append('strike')
                if link: tags.extend(('link', link))
                if kind == 'code_inline':
                    tags.append('inline_code')
                    value = token.content
                elif kind == 'image':
                    tags.append('muted')
                    value = '[Image: ' + (token.content or 'untitled') + ']'
                elif kind == 'softbreak': value = ' '
                elif kind == 'hardbreak': value = '\n'
                elif kind == 'text':
                    value = token.content
                    if task and index == 0:
                        value = re.sub(r'^\[[ xX]\]\s+', '', value, count=1)
                else: value = token.content or ''
                self.insert(value, *tags)

    def layout_tags(self, depth, quoted):
        if not depth and not quoted:
            return ()
        name = f'indent_{depth}_{quoted}'
        margin = depth * 22 + quoted * 20
        self.text.tag_configure(name, lmargin1=margin, lmargin2=margin + (18 if depth else 0))
        return (name, 'quote') if quoted else (name,)

    @staticmethod
    def plain_inline(children):
        return ''.join(t.content if t.type in ('text', 'code_inline', 'image') else
                       ' ' if t.type in ('softbreak', 'hardbreak') else '' for t in (children or []))

    def measure_table(self, rows):
        # A table's natural widths only change on reload or zoom.
        faces = self.fonts['mono_b'], self.fonts['mono']
        widths = self.glyph_widths
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                row[j] = value.replace('\t', ' ')
                for char in set(row[j]):
                    if char not in widths:
                        widths[char] = max(face.measure(char) for face in faces)
        natural = [max(sum(map(widths.get, value)) for value in col) for col in zip(*rows)]
        unit = self.fonts['mono'].measure('0')
        names = [name or f'Column {i+1}' for i, name in enumerate(rows[0])]
        indent = max(self.fonts['mono_b'].measure(name) for name in names) + 2 * unit
        return natural, unit, names, indent

    def wrapped_table(self, rows, source_lines, metrics):
        table = TableLayout(rows, self.selection.lines)
        widths = self.glyph_widths
        natural, unit, names, indent = metrics
        gap = COLUMN_GAP_CHARS * unit
        padding = 18 + (len(natural) - 1) * gap
        budget = self.layout_width - padding
        # Keep short fields intact. Never squeeze prose to less than 28
        # characters just to fit more columns on screen.
        minimum = sum(min(w, MIN_PROSE_CHARS * unit) for w in natural)
        if budget < minimum:
            self.max_width = min(self.max_width, padding + minimum - 1)
            self.stacked_table(table, source_lines, unit, names, indent)
            return
        if sum(natural) <= budget:
            self.min_width = max(self.min_width, padding + sum(natural))
        else:
            # A change in width can move tab stops in a constrained grid.
            self.min_width = self.max_width = self.layout_width
        sizes = column_widths(natural, budget)
        stops = []
        for size in sizes[:-1]:
            stops.append((stops[-1] if stops else 0) + size + gap)
        style = f'columns_{len(self.column_tags)}'
        self.column_tags.append(style)
        self.text.tag_configure(style, tabs=tuple(stops), tabstyle='tabular', wrap='char',
                                lmargin1=8, lmargin2=8, rmargin=4, spacing1=1, spacing3=1)
        for i, row in enumerate(rows):
            first = self.record_row(source_lines[i])
            cells = [list(wrap_cell(cell, size, widths.get)) for cell, size in zip(row, sizes)]
            lines = []
            positions = [[] for _ in row]
            for k in range(max(1, max(map(len, cells)))):
                parts = []
                offset = 0
                for j, chunks in enumerate(cells):
                    value = ''
                    if k < len(chunks):
                        start, value = chunks[k]
                        table.add(i, j, first + k, offset, value, start)
                        if len(chunks) > 1:
                            positions[j].append((start, start + len(value), first + k, offset))
                    else:
                        table.add(i, j, first + k, offset, '', len(row[j]))
                    parts.append(value)
                    offset += tk_length(value) + 1
                lines.append('\t'.join(parts))
            for value, spans in zip(row, positions):
                if spans:
                    self.wrapped_cells.append((value, spans))
            shade = 'table_head' if i == 0 else 'table_alt' if i % 2 == 0 else 'table'
            self.insert('\n'.join(lines) + '\n', 'table', shade, style)
        self.insert('\n', 'gap')

    def record_row(self, source_line):
        line = int(self.text.index('end-1c').split('.')[0])
        self.blocks.append((line, source_line))
        return line

    def stacked_table(self, table, source_lines, unit, names, indent):
        rows = table.rows
        # The labels can include generated names for headers left blank.
        table.rows = [names, *rows[1:]]
        # Each record is a group of label/value pairs. Use a hanging indent
        # where it leaves enough space for prose, otherwise put labels above.
        threshold = max((indent * 100 + 34) // 35, indent + 16 + MIN_PROSE_CHARS * unit)
        side_by_side = self.layout_width >= threshold
        if side_by_side:
            self.min_width = max(self.min_width, threshold)
        else:
            self.max_width = min(self.max_width, threshold - 1)
        style = f'fields_{len(self.column_tags)}'
        self.column_tags.append(style)
        self.text.tag_configure(style, wrap='word', lmargin1=8, rmargin=8,
                                lmargin2=8 + (indent if side_by_side else 0),
                                tabs=(indent,), spacing1=3, spacing2=2, spacing3=3)
        line = self.record_row(source_lines[0])
        if len(rows) == 1:
            left = 0
            for j, name in enumerate(names):
                table.add(0, j, line, left, name)
                left += tk_length(name) + 5
            self.insert('  ·  '.join(names) + '\n', 'table_head', style)
        # Build the table off-screen. One insert plus two range updates
        # avoids thousands of tiny writes to the live Tk text buffer.
        parts, labels, stripes = [], [], []
        separator = '\t' if side_by_side else '\n'
        label_lengths = [len(name.encode('utf-16-le')) // 2 for name in names]
        for i, row in enumerate(rows[1:]):
            start = line
            self.blocks.append((line, source_lines[i+1]))
            for j, (name, length, value) in enumerate(zip(names, label_lengths, row)):
                table.add(0, j, line, 0, name, label_for=i+1)
                table.add(i+1, j, line if side_by_side else line+1, length+1 if side_by_side else 0, value)
                labels.extend((f'{line}.0', f'{line}.{length}'))
                parts.extend((name, separator, value, '\n'))
                line += 1 if side_by_side else 2
            if i % 2:
                stripes.extend((f'{start}.0', f'{line}.0'))
        if parts:
            self.insert(''.join(parts), 'table', style)
            self.text.tag_add('field_name', *labels)
            if stripes:
                self.text.tag_add('table_alt', *stripes)
        self.insert('\n', 'gap')

    def split_matches(self, needle):
        """Find literal phrases split across visual lines of a single cell."""
        if len(needle) < 2:
            return
        pattern = re.compile(re.escape(needle), re.IGNORECASE)
        for value, spans in self.wrapped_cells:
            for hit in pattern.finditer(value):
                ranges = []
                for start, end, line, offset in spans:
                    if start >= hit.end():
                        break
                    a, b = max(hit.start(), start), min(hit.end(), end)
                    if a < b:
                        left = offset + len(value[start:a].encode('utf-16-le')) // 2
                        right = left + len(value[a:b].encode('utf-16-le')) // 2
                        ranges.extend((f'{line}.{left}', f'{line}.{right}'))
                if len(ranges) > 2:
                    yield tuple(ranges)

    def table(self, index, end):
        if self.wrap_tables and index in self.table_cache:
            self.wrapped_table(*self.table_cache[index])
            return
        source_lines = []
        rows = []
        row = []
        for token in self.tokens[index+1:end]:
            if token.type == 'tr_open':
                source_lines.append(token.map[0] + 1)
                row = []
            elif token.type == 'inline': row.append(self.plain_inline(token.children))
            elif token.type == 'tr_close': rows.append(row)
        if not rows:
            return
        if self.wrap_tables:
            self.table_cache[index] = rows, source_lines, self.measure_table(rows)
            self.wrapped_table(*self.table_cache[index])
            return
        table = TableLayout(rows, self.selection.lines)
        widths = [max(map(len, col)) for col in zip(*rows)]
        start = self.text.index('end-1c')
        for i, row in enumerate(rows):
            number = self.record_row(source_lines[i])
            left = 2
            for j, value in enumerate(row):
                table.add(i, j, number, left, value)
                left += tk_length(value) + widths[j] - len(value) + 2
            line = '  '.join(value.ljust(width) for value, width in zip(row, widths))
            self.insert('  ' + line + '  \n', 'table', *(['table_head'] if i == 0 else []))
        self.finish_block(start)

    def set_mode(self, mode):
        if self.mode == mode:
            return
        line = self.source_line()
        self.mode = mode
        if self.source is None:
            self.update_controls()
        else:
            self.draw()
            self.restore_line(line)

    def source_line(self):
        """Map the first visible block to the same location in the other view."""
        top = int(self.text.index('@0,0').split('.')[0])
        if self.mode == 'raw' or not self.blocks:
            return top
        i = bisect_right(self.blocks, (top, float('inf'))) - 1
        if i < 0:
            return 1
        logical, source = self.blocks[i]
        if i+1 < len(self.blocks):
            return min(source + top - logical, self.blocks[i+1][1]-1)
        return source + max(0, top - logical)

    def restore_line(self, line):
        if self.mode == 'rendered' and self.blocks:
            i = bisect_right(self.blocks, line, key=lambda b: b[1]) - 1
            if i >= 0:
                logical, source = self.blocks[i]
                end = self.blocks[i+1][0] if i+1 < len(self.blocks) else int(self.text.index('end').split('.')[0])
                line = min(logical + line - source, max(logical, end-1))
        self.text.yview(f'{line}.0')

    def render(self, source):
        self.tokens = PARSER.parse(source)
        self.table_cache.clear()
        self.has_tables = any(token.type == 'table_open' for token in self.tokens)
        self.source = source
        self.welcome.grid_remove()
        lines = source.count('\n') + int(bool(source) and not source.endswith('\n'))
        words = len(re.findall(r'\w+(?:[’\'-]\w+)*', source))
        self.stats.configure(text=f'{words:,} word{"s" if words != 1 else ""}    ·    {lines:,} line{"s" if lines != 1 else ""}')
        self.draw()

    def draw(self, reflowing=False):
        if self.reflow_timer:
            self.after_cancel(self.reflow_timer)
            self.reflow_timer = None
        self.layout_width = self.viewport()
        if self.layout_width <= 0:
            self.layout_width = 1000
        # Intersect all tables' valid width ranges. Outside that range
        # a column or label changes position, otherwise Tk wraps in place.
        self.min_width, self.max_width = 0, float('inf')
        self.selection.reset()
        self.wrapped_cells.clear()
        for name in self.column_tags:
            self.text.tag_delete(name)
        self.column_tags.clear()
        self.text.configure(state='normal', cursor='xterm')
        for block in self.horizontal_blocks.values():
            block.destroy()
        self.horizontal_blocks.clear()
        self.text.delete('1.0', 'end')
        for name in self.link_targets:
            self.text.tag_delete(name)
        self.link_targets.clear()
        self.link_count = 0
        self.headings.clear()
        self.blocks.clear()
        try:
            if self.mode == 'raw':
                self.draw_raw()
            else:
                self.draw_markdown(self.tokens)
        finally:
            self.text.configure(state='disabled')
        # Reflow recalculates heading locations but not their titles.
        if not reflowing:
            self.fill_outline()
            self.update_controls()
            self.text.yview_moveto(0)
            if not self.finding:
                self.text.focus_set()
        self.resize_page()
        self.text.xview_moveto(0)
        self.find_all(jump=False)

    def record_heading(self, index, location):
        title = self.plain_inline(self.tokens[index+1].children)
        self.headings.append((int(self.tokens[index].tag[1]), location, title or 'Untitled'))

    def draw_raw(self):
        self.insert(self.source, 'source')
        for i, token in enumerate(self.tokens):
            if not token.map:
                continue
            start, end = token.map
            location = f'{start+1}.0'
            if token.type == 'heading_open':
                self.record_heading(i, location)
                self.text.tag_add('source_heading', location, f'{end}.end')
            elif token.type in ('fence', 'code_block'):
                self.text.tag_add('source_code', location, f'{end+1}.0')

    def draw_markdown(self, tokens):
        lists, items = [], []
        quoted, role, index = 0, 'body', 0
        while index < len(tokens):
            token = tokens[index]
            kind = token.type
            if token.map and kind in ('heading_open', 'paragraph_open', 'fence', 'code_block', 'table_open', 'hr'):
                location = self.text.index('end-1c')
                if kind != 'table_open':
                    self.blocks.append((int(location.split('.')[0]), token.map[0]+1))
            if kind == 'heading_open':
                self.record_heading(index, location)
                role = token.tag
            elif kind == 'heading_close':
                self.insert('\n', role)
                self.insert('\n', 'gap')
                role = 'body'
            elif kind == 'blockquote_open': quoted += 1
            elif kind == 'blockquote_close': quoted -= 1
            elif kind in ('bullet_list_open', 'ordered_list_open'):
                start = token.attrGet('start')
                lists.append([kind, int(start) if start is not None else 1])
            elif kind in ('bullet_list_close', 'ordered_list_close'):
                lists.pop()
                if not lists: self.insert('\n')
            elif kind == 'list_item_open':
                item = lists[-1]
                marker = '• ' if item[0] == 'bullet_list_open' else f'{item[1]}. '
                item[1] += 1
                items.append(marker)
            elif kind == 'list_item_close': items.pop()
            elif kind == 'inline':
                extra = self.layout_tags(len(lists), quoted)
                task = False
                if items and items[-1] is not None:
                    marker = items[-1]
                    first = (token.children or [None])[0]
                    match = re.match(r'^\[([ xX])\]\s+', first.content) if first and first.type == 'text' else None
                    if match and marker == '• ':
                        marker = '☑ ' if match[1].lower() == 'x' else '☐ '
                        task = True
                    self.insert(marker, *extra, 'accent', *(['checkbox'] if task else []))
                    items[-1] = None
                if role != 'body':
                    extra += (role,)
                self.inline(token.children, role, extra, task)
            elif kind == 'paragraph_close':
                self.insert('\n')
                if not token.hidden:
                    self.insert('\n', 'gap')
            elif kind in ('fence', 'code_block'):
                self.insert(token.content if token.content.endswith('\n') else token.content + '\n', 'code')
                self.finish_block(location, inset=12)
            elif kind == 'hr': self.insert('────────────────────────\n\n', 'rule')
            elif kind == 'table_open':
                end = index + 1
                while end < len(tokens) and tokens[end].type != 'table_close': end += 1
                self.table(index, end)
                index = end
            index += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', nargs='?', type=Path, help='Markdown file to open')
    parser.add_argument('--light', action='store_true', help='start in light mode (default: dark)')
    parser.add_argument('--raw', action='store_true', help='show Markdown source')
    parser.add_argument('--version', action='version', version=f'{APP} {VERSION}')
    args = parser.parse_args()
    root = tk.Tk(className='MDView')
    root.title(APP)
    root.geometry('1060x740')
    root.minsize(490, 360)
    viewer = Viewer(root, theme='light' if args.light else 'dark',
                    mode='raw' if args.raw else 'rendered')
    if args.file:
        viewer.safe_open(args.file)
    root.mainloop()


if __name__ == '__main__':
    main()
