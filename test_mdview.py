import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from pathlib import Path

from mdview import Viewer, resolve_link


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self.viewer = Viewer(self.root)
        self.text = self.viewer.text

    def tearDown(self):
        self.viewer.destroy()

    def rendered(self, source):
        self.viewer.render(source)
        return self.text.get('1.0', 'end-1c')

    def test_default_theme_is_dark_across_document_and_toolbar(self):
        from tkinter import ttk
        self.assertEqual(self.viewer.theme, 'dark')
        self.assertEqual(self.text.cget('background'), '#161a21')
        self.assertEqual(self.text.cget('foreground'), '#d8dfe8')
        self.assertEqual(self.text.tag_cget('code', 'background'), '#212b36')
        self.assertEqual(self.text.tag_cget('table_head', 'background'), '#303d4b')
        self.assertEqual(ttk.Style(self.root).lookup('TFrame', 'background'), '#1e242d')
        self.assertEqual(self.viewer.icons[self.viewer.theme_button], 'sun')

    def test_theme_toggle_preserves_rendered_text_zoom_and_selection(self):
        source = '# Heading\n\nUse `--help` and [Example](https://example.com).'
        original = self.rendered(source)
        self.viewer.change_zoom(2)
        self.text.tag_add('sel', '1.0', '1.7')
        self.viewer.theme_button.invoke()
        self.assertEqual(self.viewer.theme, 'light')
        self.assertEqual(self.text.cget('background'), '#ffffff')
        self.assertEqual(self.text.tag_cget('code', 'background'), '#f0f5f7')
        self.assertEqual(self.text.get('1.0', 'end-1c'), original)
        self.assertEqual(self.viewer.zoom, 2)
        self.assertEqual(self.text.get('sel.first', 'sel.last'), 'Heading')
        self.assertEqual(str(self.text.cget('state')), 'disabled')
        self.viewer.theme_button.invoke()
        self.assertEqual(self.viewer.theme, 'dark')
        self.assertEqual(self.text.cget('background'), '#161a21')

    def test_explicit_light_startup(self):
        self.viewer.destroy()
        self.viewer = Viewer(self.root, theme='light')
        self.text = self.viewer.text
        self.assertEqual(self.text.cget('background'), '#ffffff')
        self.assertEqual(self.viewer.icons[self.viewer.theme_button], 'moon')

    def test_toolbar_reuses_artwork_with_a_large_repeat_area(self):
        view = self.viewer
        original = view.symbols
        self.assertLess(view.outline_button.winfo_reqwidth(), 64)
        for tile in view.root.tiles.values():
            self.assertGreaterEqual(tile.width() - 16, 100)
            self.assertGreaterEqual(tile.height() - 16, 24)
        view.toggle_theme()
        self.assertIsNot(view.symbols, original)
        view.toggle_theme()
        self.assertIs(view.symbols, original)
        self.assertEqual(len(view.theme_images), 2)

    def test_zoom_before_first_use_of_heading_font(self):
        view = self.viewer
        self.assertNotIn('font_h2_i', view.fonts)
        view.change_zoom(3)
        self.rendered('## *Heading*')
        self.assertEqual(view.fonts['font_h2_i'].cget('size'), 24)
        view.change_zoom(-3)
        self.assertEqual(view.fonts['font_h2_i'].cget('size'), 21)

    def test_table_cache_is_invalidated_on_zoom_and_open(self):
        view = self.viewer
        self.rendered('| A | B |\n|---|---|\n| First | One |')
        data = next(iter(view.table_cache.values()))
        view.reflow()
        self.assertIs(next(iter(view.table_cache.values())), data)
        view.change_zoom(2)
        self.assertIsNot(next(iter(view.table_cache.values())), data)
        text = self.rendered('| A | B |\n|---|---|\n| Next | Two |')
        self.assertIn('Next', text)
        self.assertNotIn('First', text)

    def test_heading_and_nested_emphasis(self):
        result = self.rendered('# Heading\n\n**bold and *italic***\n')
        self.assertNotIn('# Heading', result)
        self.assertNotIn('**', result)
        self.assertIn('Heading', result)
        self.assertIn('font_h1', self.text.tag_names('1.0'))
        index = self.text.search('italic', '1.0')
        self.assertIn('font_body_bi', self.text.tag_names(index))

    def test_lists_and_tasks(self):
        result = self.rendered('- first\n  - nested\n- [x] done\n- [ ] todo\n\n7. seven\n8. eight')
        for expected in ('• first', '• nested', '☑ done', '☐ todo', '7. seven', '8. eight'):
            self.assertIn(expected, result)
        self.assertNotIn('- [', result)

    def test_code_preserves_literal_syntax(self):
        result = self.rendered('```bash\n# comment\necho **literal**\n```\n\nUse `--help`')
        self.assertIn('# comment\necho **literal**', result)
        self.assertNotIn('```', result)
        self.assertIn('code', self.text.tag_names(self.text.search('# comment', '1.0')))
        self.assertIn('inline_code', self.text.tag_names(self.text.search('--help', '1.0')))

    def test_table_and_quote(self):
        result = self.rendered('| Name | Status |\n| --- | --- |\n| A | **OK** |\n\n> Quoted')
        self.assertIn('Name', result)
        self.assertIn('OK', result)
        self.assertNotIn('---', result)
        self.assertNotIn('**OK**', result)
        self.assertNotIn('> Quoted', result)
        self.assertIn('quote', self.text.tag_names(self.text.search('Quoted', '1.0')))

    def test_links_and_no_automatic_image_loading(self):
        result = self.rendered('[Example](https://example.com) ![remote](https://example.com/a.png)')
        self.assertIn('Example', result)
        self.assertIn('remote', result)
        self.assertNotIn('https://', result)
        self.assertIn('link', self.text.tag_names('1.0'))
        self.assertFalse(self.text.image_names())

    def test_open_reload_readonly_and_error_preserves_document(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'my notes.md'
            path.write_text('# Initial', encoding='utf-8')
            self.viewer.open_path(path)
            self.assertIn('Initial', self.text.get('1.0', 'end'))
            path.write_text('# Updated', encoding='utf-8')
            self.viewer.reload()
            self.assertIn('Updated', self.text.get('1.0', 'end'))
            self.assertEqual(str(self.text['state']), 'disabled')
            with self.assertRaises(OSError):
                self.viewer.open_path(Path(directory) / 'missing.md')
            self.assertIn('Updated', self.text.get('1.0', 'end'))

    def test_html_is_not_executed(self):
        result = self.rendered('<script>alert(1)</script>')
        self.assertIn('<script>', result)

    def test_rerender_replaces_previous_text(self):
        self.rendered('# First')
        result = self.rendered('# Second')
        self.assertNotIn('First', result)
        self.assertIn('Second', result)

    def test_empty_and_unicode(self):
        self.assertEqual(self.rendered('').strip(), '')
        self.assertIn('سلام — café', self.rendered('# سلام — café'))


    def test_switch_preserves_source_exactly_and_blocks_link_activation(self):
        source = '# Notes\n\n[docs](other.md)\t **بله**  \n\n```text\n<test>\n```\n'
        rendered = self.rendered(source)
        self.viewer.mode_buttons['raw'].invoke()
        self.assertEqual(self.text.get('1.0', 'end-1c'), source)
        self.assertFalse(self.viewer.link_targets)
        self.assertEqual(str(self.text['state']), 'disabled')
        self.assertIn('source_heading', self.text.tag_names('1.0'))
        self.assertIn('source_code', self.text.tag_names('6.0'))
        self.viewer.mode_buttons['rendered'].invoke()
        self.assertEqual(self.text.get('1.0', 'end-1c'), rendered)
        self.assertEqual(list(self.viewer.link_targets.values()), ['other.md'])

    def test_raw_open_reload_and_external_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'new.md'
            path.write_bytes(b'\xef\xbb\xbf# One\r\n\r\n**two**')
            self.viewer.set_mode('raw')
            self.viewer.open_path(path)
            self.assertEqual(self.text.get('1.0', 'end-1c'), '# One\n\n**two**')
            self.viewer.change_zoom(2)
            self.viewer.toggle_theme()
            path.write_text('# Three')
            self.viewer.set_mode('rendered')
            self.assertIn('One', self.text.get('1.0', 'end'))
            self.viewer.set_mode('raw')
            self.viewer.reload()
            self.assertEqual(self.text.get('1.0', 'end-1c'), '# Three')
            self.assertEqual(self.viewer.zoom, 2)
            self.assertEqual(self.viewer.theme, 'light')
            self.assertIn('1 line', self.viewer.stats.cget('text'))
            path.write_bytes(b'\xff')
            with self.assertRaises(UnicodeDecodeError):
                self.viewer.reload()
            self.assertEqual(self.text.get('1.0', 'end-1c'), '# Three')
            self.assertEqual(path.read_bytes(), b'\xff')

    def test_search_cycle_and_switch(self):
        self.rendered('**One** two ONE. [text](one.md)')
        self.viewer.show_find()
        self.viewer.query.set('one')
        self.viewer.find_all()
        self.assertEqual(len(self.viewer.matches), 2)
        self.assertEqual(self.text.get('current.first', 'current.last'), 'One')
        self.viewer.next_match(-1)
        self.assertEqual(self.text.get('current.first', 'current.last'), 'ONE')
        self.viewer.next_match()
        self.assertEqual(self.viewer.current, 0)
        self.viewer.set_mode('raw')
        self.assertEqual(len(self.viewer.matches), 3)
        self.viewer.query.set('**')
        self.viewer.find_all()
        self.assertEqual(len(self.viewer.matches), 2)
        self.viewer.query.set('none')
        self.viewer.find_all()
        self.assertEqual(self.viewer.counter.cget('text'), 'No matches')
        self.viewer.query.set('one')
        self.viewer.hide_find()
        self.assertFalse(self.text.tag_ranges('match'))
        self.assertFalse(self.viewer.search_timer)

    def test_outline_tracks_heading_positions(self):
        self.rendered('# Title\n\n**Body**\n\n## A `word`\n\n```\n# ignored\n```')
        self.assertEqual([h[2] for h in self.viewer.headings], ['Title', 'A word'])
        for _, pos, title in self.viewer.headings:
            self.assertEqual(self.text.get(pos, pos+' lineend'), title)
        self.viewer.set_mode('raw')
        self.assertEqual(self.viewer.headings[1], (2, '5.0', 'A word'))
        self.viewer.go_heading(1)
        self.assertEqual(self.viewer.heading_index, 1)
        self.viewer.toggle_outline()
        self.assertTrue(self.viewer.sidebar.winfo_manager())
        self.viewer.render('Plain text')
        self.assertFalse(self.viewer.sidebar.winfo_manager())
        self.assertFalse(self.viewer.headings)

    def test_raw_empty_and_unicode_find(self):
        self.viewer.set_mode('raw')
        self.assertEqual(self.rendered(''), '')
        self.rendered('سلام\n\n- привет\nسلام')
        self.viewer.show_find()
        self.viewer.query.set('سلام')
        self.viewer.find_all()
        self.assertEqual(len(self.viewer.matches), 2)
        self.assertEqual(self.text.get('current.first', 'current.last'), 'سلام')


    def test_ctrl_e_precedes_native_text_navigation(self):
        view = self.viewer
        self.rendered('# A\n\nhello\n\n# B\n\n' + 'more\n\n'*50)
        # A root-only binding runs after Tk's default end-of-line shortcut.
        handler = self.text.bind('<Control-e>')
        self.assertTrue(handler)
        self.assertIn('break', handler)
        view.set_mode('raw')
        self.assertIn('hello', self.text.get('1.0', 'end'))


    def test_wrap_mode_is_default_and_raw_stays_intact(self):
        source = '| ID | Details |\n|---|---|\n| 42 | ' + ('Text here. ' * 70) + 'last |\n'
        rendered = self.rendered(source)
        self.assertTrue(self.viewer.wrap_tables)
        self.assertFalse(self.viewer.horizontal_blocks)
        self.assertTrue(self.viewer.wrapped_cells)
        self.assertIn('last', rendered)
        self.viewer.wrap_button.invoke()
        self.assertFalse(self.viewer.wrap_tables)
        self.assertEqual(len(self.viewer.horizontal_blocks), 1)
        self.viewer.set_mode('raw')
        self.assertEqual(self.text.get('1.0', 'end-1c'), source)
        self.assertFalse(self.viewer.wrap_button.winfo_manager())
        self.viewer.set_mode('rendered')
        self.viewer.wrap_button.invoke()
        self.assertEqual(self.text.get('1.0', 'end-1c'), rendered)

    def test_find_phrase_across_visual_lines_and_long_tokens(self):
        token = 'unbroken' * 55 + 'tail'
        value = 'word ' * 90 + 'end'
        self.rendered(f'| Name | Notes |\n|---|---|\n| {token} | {value} |')
        self.viewer.show_find()
        for needle in [token, value]:
            self.viewer.query.set(needle)
            self.viewer.find_all()
            self.assertEqual(len(self.viewer.matches), 1)
            self.assertGreater(len(self.text.tag_ranges('current')), 2)
            self.viewer.next_match()
            self.assertEqual(self.viewer.current, 0)
        self.viewer.hide_find()

    def test_responsive_column_budget(self):
        from mdview import column_widths, wrap_cell
        self.assertEqual(column_widths([3, 11, 90, 400], 80), [3, 11, 33, 33])
        self.assertEqual(column_widths([4, 5, 6], 140), [4, 5, 6])
        self.assertEqual(list(wrap_cell('abc def ghi', 8, lambda c: 1)), [(0, 'abc def'), (8, 'ghi')])
        self.assertEqual(list(wrap_cell('abcdefghij', 4, lambda c: 1)), [(0, 'abcd'), (4, 'efgh'), (8, 'ij')])


class ScrollingTests(unittest.TestCase):
    """Use a mapped Text widget to check actual line geometry and Tk events."""

    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk(className='MDViewer')
        cls.root.geometry('880x640')
        cls.viewer = Viewer(cls.root)
        cls.text = cls.viewer.text
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self.root.geometry('880x640')
        self.viewer.hide_find()
        self.viewer.wrap_tables = False
        self.viewer.set_mode('rendered')
        self.viewer.change_zoom(-self.viewer.zoom)
        self.root.update()

    @staticmethod
    def table(size=140, value='LastColumn'):
        return ('| Title | Details | End |\n|---|---|---|\n'
                f'| FirstCell | {"a" * size} | {value} |\n\n')

    def render_blocks(self, doc):
        self.viewer.render(doc)
        self.root.update()
        return list(self.viewer.horizontal_blocks.values())

    def visible(self, value):
        index = self.text.search(value, '1.0')
        self.assertTrue(index)
        return (self.text.bbox(index) is not None and
                self.text.bbox(f'{index}+{len(value)-1}c') is not None)

    matrix = ('Name | State | Owner\n---|---|---\n'
              'Alpha | In progress | Nina\nBeta | Ready | Sam\nGamma | Done | Lee\n')

    def pointer(self, event, word, offset=0, state=0):
        index = self.text.search(word, '1.0')
        self.assertTrue(index, word)
        x, y, w, h = self.text.bbox(f'{index}+{offset}c')
        self.text.event_generate(event, x=x+1, y=y+h//2, state=state)
        self.root.update()

    def drag(self, start, end, state=0, a=0, b=0):
        self.pointer('<ButtonPress-1>', start, a, state)
        self.pointer('<Motion>', end, b, state | 256)
        self.pointer('<ButtonRelease-1>', end, b, state | 256)

    def assert_copy(self, value, event='<<Copy>>'):
        t = self.text
        with patch.object(t, 'clipboard_clear') as clear, patch.object(t, 'clipboard_append') as append:
            t.event_generate(event)
            self.root.update()
            clear.assert_called_once()
            append.assert_called_once_with(value)

    def menu_at(self, word):
        with patch.object(tk.Menu, 'tk_popup') as popup:
            self.pointer('<Button-3>', word)
            popup.assert_called_once()
        menu = self.viewer.selection.menu
        return {menu.entrycget(i, 'label'): lambda i=i: menu.invoke(i)
                for i in range(menu.index('end')+1) if menu.type(i) == 'command'}

    def test_selection_stops_at_cell_edges_and_copy_uses_source(self):
        self.viewer.wrap_tables = True
        self.render_blocks(self.matrix)
        self.drag('In progress', 'Nina', a=3)
        self.assert_copy('progress')
        self.assertEqual(self.text.get('sel.first', 'sel.last'), 'progress')
        self.drag('Ready', 'Alpha', a=4)
        self.assert_copy('Read')
        self.drag('Gamma', 'Gamma', a=1, b=4)
        self.assert_copy('amm')

    def test_selection_wrapped_partial_and_full_cell(self):
        self.viewer.wrap_tables = True
        long = 'begin ' + 'some more interesting words ' * 5 + 'finish'
        self.render_blocks(self.matrix.replace('In progress', long))
        self.assertTrue(self.viewer.wrapped_cells)
        self.drag('begin', 'finish', a=2, b=4)
        self.assert_copy(long[2:-2])
        self.assertNotIn('sel', self.text.tag_names(self.text.search('Nina', '1.0')))
        self.assertNotIn('sel', self.text.tag_names(self.text.search('Alpha', '1.0')))
        self.menu_at('finish')['Select cell']()
        self.assert_copy(long)
        self.assertGreater(len(self.text.tag_ranges('sel')), 2)
        self.menu_at('finish')['Select row']()
        self.assert_copy('Alpha\t'+long+'\tNina')

    def test_column_row_gestures_and_context_ranges(self):
        self.viewer.wrap_tables = True
        self.render_blocks(self.matrix)
        self.drag('Ready', 'Ready', state=4)
        self.assert_copy('State\nIn progress\nReady\nDone')
        self.assertNotIn('sel', self.text.tag_names(self.text.search('Beta', '1.0')))
        with patch.object(self.viewer.selection, 'put') as put:
            self.menu_at('In progress')['Copy column values']()
            put.assert_called_once_with('In progress\nReady\nDone')
        self.menu_at('Nina')['Add column']()
        self.assert_copy('State\tOwner\nIn progress\tNina\nReady\tSam\nDone\tLee')
        self.drag('Owner', 'State', state=4)
        self.assert_copy('State\tOwner\nIn progress\tNina\nReady\tSam\nDone\tLee')
        self.drag('Done', 'Ready', state=1)
        self.assert_copy('Beta\tReady\tSam\nGamma\tDone\tLee')
        self.menu_at('Alpha')['Select row']()
        self.menu_at('Lee')['Add row']()
        self.assert_copy('Alpha\tIn progress\tNina\nGamma\tDone\tLee')
        self.menu_at('Lee')['Extend rows to here']()
        self.assert_copy('Alpha\tIn progress\tNina\nBeta\tReady\tSam\nGamma\tDone\tLee')

    def test_selection_stacked_labels_and_empty_values(self):
        self.viewer.wrap_tables = True
        long = 'description ' * 6
        doc = self.matrix.replace('Ready', '').replace('Gamma | Done | Lee', f'{long}|{long}|{long}')
        self.root.geometry('590x640')
        self.root.update()
        self.render_blocks(doc)
        self.assertEqual(self.viewer.column_tags, ['fields_0'])
        self.menu_at('In progress')['Select column']()
        self.assert_copy('State\nIn progress\n\n'+long.strip())
        self.menu_at('Beta')['Select row']()
        self.assert_copy('Beta\t\tSam')
        self.menu_at('State')['Select row']()
        self.assert_copy('Alpha\tIn progress\tNina')
        self.menu_at('Owner')['Select column']()
        self.assert_copy('Owner\nNina\nSam\n'+long.strip())

    def test_selection_after_pan_and_unicode(self):
        block, = self.render_blocks(self.table(value='LastColumn'))
        block.move(block.width)
        self.root.update()
        self.menu_at('LastColumn')['Select column']()
        self.assert_copy('End\nLastColumn')
        self.render_blocks(self.matrix.replace('Alpha', '🌲A').replace('Ready', 'ممتاز'))
        self.menu_at('In progress')['Select column']()
        self.assert_copy('State\nIn progress\nممتاز\nDone')
        self.assertIn('sel', self.text.tag_names(self.text.search('In progress', '1.0')))
        self.assertNotIn('sel', self.text.tag_names(self.text.search('Nina', '1.0')))

    def test_menu_native_raw_links_and_select_all(self):
        doc = 'Normal words [home](https://example.org)\n\n' + self.matrix
        self.render_blocks(doc)
        self.assertNotIn('Copy', self.menu_at('Normal'))
        self.drag('Normal', 'words', b=3)
        menu = self.menu_at('home')
        self.assertIn('Open link', menu)
        self.assertNotIn('Select row', menu)
        with patch.object(self.viewer.selection, 'put') as put:
            menu['Copy']()
            put.assert_called_once_with('Normal wor')
            menu['Copy link address']()
            put.assert_called_with('https://example.org')
        menu['Find selection']()
        self.assertEqual(self.viewer.query.get(), 'Normal wor')
        self.viewer.hide_find()
        self.menu_at('Alpha')['Select table']()
        self.assert_copy('Name\tState\tOwner\nAlpha\tIn progress\tNina\nBeta\tReady\tSam\nGamma\tDone\tLee')
        self.menu_at('Beta')['Select all']()
        self.assert_copy(self.text.get('1.0', 'end-1c'))
        self.menu_at('Beta')['Show raw Markdown']()
        self.root.update()
        self.assertNotIn('Select column', self.menu_at('Beta'))
        self.drag('Alpha', 'Nina', b=2)
        self.assert_copy('Alpha | In progress | Ni')

    def test_double_click_keyboard_copy_and_context_dismissal(self):
        self.viewer.wrap_tables = True
        self.render_blocks(self.matrix)
        t = self.text
        for clock in (10000, 10100):
            x, y, _, h = t.bbox(t.search('In progress', '1.0'))
            t.event_generate('<ButtonPress-1>', x=x+1, y=y+h//2, time=clock)
            t.event_generate('<ButtonRelease-1>', x=x+1, y=y+h//2, time=clock+20)
        self.root.update()
        self.assertEqual(self.viewer.selection.selected(), 'In progress')
        t.focus_force()
        self.root.update()
        self.assert_copy('In progress', '<Control-Key-c>')
        try:
            self.pointer('<Button-3>', 'In progress')
            menu = self.viewer.selection.menu
            self.assertTrue(menu.winfo_ismapped())
            self.assertEqual(menu.entrycget(0, 'label'), 'Copy')
            menu.event_generate('<Key-Escape>')
            self.root.update()
            self.assertFalse(menu.winfo_ismapped())
        finally:
            self.root.tk.call('tk::MenuUnpost', '')
        self.assert_copy('In progress')
        t.event_generate('<Control-Key-2>')
        self.root.update()
        self.assertEqual(self.viewer.mode, 'raw')
        self.assertFalse(self.viewer.selection.selected())

    def test_selection_clamps_to_table_and_stays_scoped_after_scroll(self):
        self.viewer.wrap_tables = True
        self.render_blocks(self.matrix + '\nOutside\n\n' + self.matrix.replace('Alpha', 'Delta'))
        self.drag('Ready', 'Delta', state=1)
        self.assert_copy('Beta\tReady\tSam\nGamma\tDone\tLee')
        self.assertNotIn('Add row', self.menu_at('Delta'))
        self.assertNotIn('sel', self.text.tag_names(self.text.search('Outside', '1.0')))
        self.render_blocks(self.matrix + ''.join(f'Row{i} | Good | Joe\n' for i in range(120)))
        self.pointer('<ButtonPress-1>', 'Beta', state=1)
        t = self.text
        t.event_generate('<Motion>', x=42, y=t.winfo_height()+15, state=257)
        initial = self.viewer.selection.selected()
        self.root.after(200, self.root.quit)
        self.root.mainloop()
        t.event_generate('<ButtonRelease-1>', x=42, y=t.winfo_height()+15, state=257)
        self.assertIsNone(self.viewer.selection.scroll_timer)
        self.assertGreater(len(self.viewer.selection.selected()), len(initial))

    def test_wrap_reflows_by_available_space_and_zoom(self):
        self.viewer.wrap_tables = True
        unit = self.viewer.fonts['mono'].measure('0')
        # Set the window width relative to the display's current font metrics.
        self.root.geometry(f'{unit*96 + 30}x640')
        self.root.update()
        doc = ('| ID | Description | Results | Owner |\n|---|---|---|---|\n'
               '| 15 | ' + 'several useful words ' * 5 + '| ' + 'detailed results ' * 6 + '| Maya |\n')
        self.assertFalse(self.render_blocks(doc))
        self.assertEqual(self.viewer.column_tags, ['columns_0'])
        self.assertTrue(self.visible('Maya'))
        self.assertEqual(self.text.xview(), (0., 1.))
        self.assertEqual(self.text.bbox(self.text.search('Owner', '1.0'))[0],
                         self.text.bbox(self.text.search('Maya', '1.0'))[0])
        self.viewer.change_zoom(12)
        self.root.update()
        self.assertEqual(self.viewer.column_tags, ['fields_0'])
        self.assertEqual(self.text.xview(), (0., 1.))
        self.assertTrue(self.text.search('Maya', '1.0'))
        self.viewer.change_zoom(-12)
        self.root.update()
        self.assertEqual(self.viewer.column_tags, ['columns_0'])
        self.root.geometry(f'{unit*54 + 30}x520')
        self.root.update()
        self.root.after(200, self.root.quit)
        self.root.mainloop()
        self.assertEqual(self.viewer.column_tags, ['fields_0'])
        self.assertFalse(self.viewer.horizontal_blocks)
        self.assertEqual(self.text.xview(), (0., 1.))

    def test_many_columns_do_not_collapse_into_slivers(self):
        self.viewer.wrap_tables = True
        names = [f'Field {n}' for n in range(18)]
        values = [f'This field contains several words with value {n}' for n in range(18)]
        doc = '|'.join(names) + '\n' + '|'.join(['---']*18) + '\n' + '|'.join(values)
        self.assertFalse(self.render_blocks(doc))
        self.assertEqual(self.viewer.column_tags, ['fields_0'])
        content = self.text.get('1.0', 'end')
        for name, value in zip(names, values):
            self.assertIn(name, content)
            self.assertIn(value, content)
        self.assertEqual(self.text.xview(), (0., 1.))

    def test_full_width_with_outline_and_zoom(self):
        self.root.geometry('1910x640')
        self.root.update()
        block, = self.render_blocks('# Overview\n\n## Tasks\n\n' + self.table(350))
        for zoom in (0, 3):
            if zoom:
                self.viewer.change_zoom(zoom)
                self.root.update()
            self.assertEqual(self.text.bbox('1.0')[0], 8)
            self.assertEqual(block.viewport, self.text.winfo_width() - 16)
            self.assertEqual(block.bar.winfo_width(), block.viewport)
            self.assertEqual(str(block.bar.cget('cursor')), 'hand2')
            self.assertEqual(str(block.track.cget('cursor')), 'hand2')
            self.assertEqual(str(self.text.cget('cursor')), 'xterm')
        self.viewer.set_mode('raw')
        self.root.update()
        self.assertEqual(self.text.bbox('1.0')[0], 8)

    def test_drag_independent_tables(self):
        one, two = self.render_blocks('# List\n\n' + self.table() + self.table(170, 'AnotherEnd'))
        self.assertTrue(one.bar.winfo_ismapped())
        self.assertTrue(two.bar.winfo_ismapped())
        self.assertFalse(self.visible('LastColumn'))
        before = self.text.get('1.0', 'end-1c')
        header = self.text.bbox('1.0')
        bar = one.bar
        y = bar.winfo_height() // 2
        x = next(x for x in range(bar.winfo_width()) if bar.identify(x, y) == 'thumb')
        bar.event_generate('<ButtonPress-1>', x=x+3, y=y)
        bar.event_generate('<B1-Motion>', x=bar.winfo_width()-1, y=y)
        bar.event_generate('<ButtonRelease-1>', x=bar.winfo_width()-1, y=y)
        self.root.update()
        self.assertTrue(self.visible('LastColumn'))
        self.assertEqual(one.bar.get()[1], 1)
        self.assertEqual(two.offset, 0)
        self.assertFalse(self.visible('AnotherEnd'))
        self.assertEqual(self.text.bbox('1.0'), header)
        self.assertEqual(self.text.get('1.0', 'end-1c'), before)
        self.assertEqual(self.text.xview()[0], 0)

    def test_shift_wheel_and_find_in_both_directions(self):
        block, = self.render_blocks(self.table(210))
        x, y, _, _ = self.text.bbox('2.2')
        self.text.event_generate('<Shift-Button-5>', x=x, y=y)
        self.root.update()
        self.assertGreater(block.offset, 0)
        self.text.event_generate('<Shift-Button-4>', x=x, y=y)
        self.root.update()
        self.assertEqual(block.offset, 0)
        self.viewer.show_find()
        for needle in ('LastColumn', 'FirstCell', 'LastColumn'):
            self.viewer.query.set(needle)
            self.viewer.find_all()
            self.root.update()
            self.assertTrue(self.visible(needle), needle)
            self.assertEqual(self.text.get('current.first', 'current.last'), needle)

    def test_fitting_table_resize_preserves_selection(self):
        self.viewer.wrap_tables = True
        self.render_blocks(self.table(3))
        self.text.tag_add('sel', '1.0', '1.end')
        self.root.geometry('850x600')
        self.root.update()
        self.assertIsNone(self.viewer.reflow_timer)
        self.assertTrue(self.text.tag_ranges('sel'))
        self.assertEqual(self.viewer.layout_width, self.viewer.viewport())

    def test_batched_table_labels_and_following_heading(self):
        self.viewer.wrap_tables = True
        values = [f'Long description for item {i} with multiple words' for i in range(12)]
        labels = [f'Field {i}' for i in range(12)]
        row = '|'.join(values)
        doc = ('|'.join(labels) + '\n' + '|'.join(['---'] * 12) + '\n' + row + '\n' + row +
               '\n\n## After the table')
        self.render_blocks(doc)
        for zoom in (0, 8):
            self.viewer.change_zoom(zoom)
            self.root.update()
            self.assertEqual(len(self.text.tag_ranges('field_name')), 2 * 12 * 2)
            self.assertNotIn('field_name', self.text.tag_names(self.text.search(values[0], '1.0')))
            heading = self.viewer.headings[-1][1]
            self.assertEqual(self.text.get(heading, heading + ' lineend'), 'After the table')
            self.assertEqual(self.text.get('1.0', 'end').count(values[0]), 2)
            self.assertTrue(self.text.tag_ranges('table_alt'))

    def test_zoom_and_resize(self):
        block, = self.render_blocks(self.table(105))
        block.scroll('moveto', 1)
        for amount in (5, -5):
            self.viewer.change_zoom(amount)
            self.root.update()
            self.assertTrue(self.visible('LastColumn'))
            self.assertEqual(block.bar.get()[1], 1)
        self.root.geometry('540x500')
        self.root.update()
        self.assertTrue(self.visible('LastColumn'))
        self.assertLessEqual(block.bar.winfo_width(), self.text.winfo_width())
        block, = self.render_blocks(self.table(50))
        self.assertTrue(block.bar.winfo_ismapped())
        self.root.geometry('880x640')
        self.root.update()
        self.assertFalse(block.bar.winfo_ismapped())
        self.assertTrue(self.visible('FirstCell'))
        self.assertTrue(self.visible('LastColumn'))

    def test_mode_switch_and_code_block(self):
        doc = self.table(3) + '```\n' + ('x' * 132) + ' final_token\n```\n'
        short, code = self.render_blocks(doc)
        self.assertFalse(short.bar.winfo_ismapped())
        self.assertTrue(code.bar.winfo_ismapped())
        code.scroll('moveto', 1)
        self.root.update()
        self.assertTrue(self.visible('final_token'))
        self.viewer.set_mode('raw')
        self.root.update()
        self.assertEqual(self.text.get('1.0', 'end-1c'), doc)
        self.assertFalse(self.text.window_names())
        self.assertFalse(self.viewer.horizontal_blocks)
        self.viewer.set_mode('rendered')
        self.root.update()
        self.assertEqual(len(self.text.window_names()), 2)
        self.render_blocks('No tables here')
        self.assertFalse(self.text.window_names())


class LinkTests(unittest.TestCase):
    def test_allow_only_explicit_web_and_markdown_targets(self):
        base = Path('/tmp/docs/readme.md')
        self.assertEqual(resolve_link('https://example.com', base), ('web', 'https://example.com'))
        self.assertEqual(resolve_link('other%20file.md', base), ('file', Path('/tmp/docs/other file.md')))
        self.assertIsNone(resolve_link('javascript:alert(1)', base))
        self.assertIsNone(resolve_link('file:///etc/passwd', base))
        self.assertIsNone(resolve_link('data:text/html,hello', base))
        self.assertIsNone(resolve_link('//example.com/file.md', base))


if __name__ == '__main__':
    unittest.main()
