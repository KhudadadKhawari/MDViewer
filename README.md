# MDViewer

A read-only Markdown viewer for Linux. Switch between a formatted document and its Markdown source with **Ctrl+E**. Both views use the same in-memory copy. Files stay local, and MDViewer never writes to them.

**[Download the latest release](https://github.com/KhudadadKhawari/MDViewer/releases/latest)** · [All versions](https://github.com/KhudadadKhawari/MDViewer/releases) · [Builds and tests](https://github.com/KhudadadKhawari/MDViewer/actions/workflows/build.yml)

| Distribution | Download 1.0.0 | Install from the download directory |
| --- | --- | --- |
| Ubuntu / Debian | [DEB](https://github.com/KhudadadKhawari/MDViewer/releases/download/v1.0.0/mdview_1.0.0_all.deb) | `sudo apt install ./mdview_1.0.0_all.deb` |
| Fedora | [RPM](https://github.com/KhudadadKhawari/MDViewer/releases/download/v1.0.0/mdviewer-1.0.0-1.noarch.rpm) | `sudo dnf install ./mdviewer-1.0.0-1.noarch.rpm` |
| Arch Linux | [Pacman package](https://github.com/KhudadadKhawari/MDViewer/releases/download/v1.0.0/mdviewer-1.0.0-1-any.pkg.tar.zst) | `sudo pacman -U ./mdviewer-1.0.0-1-any.pkg.tar.zst` |
| Linux with snapd on x86-64 | [Local Snap](https://github.com/KhudadadKhawari/MDViewer/releases/download/v1.0.0/mdviewer_1.0.0_amd64.snap) | `sudo snap install --dangerous ./mdviewer_1.0.0_amd64.snap` |

Choose one package. To verify the download, save [SHA256SUMS](https://github.com/KhudadadKhawari/MDViewer/releases/download/v1.0.0/SHA256SUMS) in the same folder and run `sha256sum --ignore-missing -c SHA256SUMS`. Check for your filename and **OK**. Native packages depend on Python 3.10 or later and distribution libraries. The local Snap is a standalone GitHub build. The `--dangerous` flag skips Snap Store signature verification. The Store name `mdview` belongs to a different project.

![A fictional astronomy guide open in MDViewer](store/screenshots/01-reading.png)

## Ubuntu APT updates

[Launchpad PPA setup and release instructions](packaging/launchpad.md) cover Ubuntu 22.04, 24.04 and 26.04 LTS. The package name stays `mdview` for upgrades. Until a package is published for your series on Launchpad, use the DEB above.

## Try it from source on Ubuntu

```sh
sudo apt install python3-tk python3-markdown-it python3-cairo
/usr/bin/python3 mdview.py example.md
```

Try the [island guide](samples/island-trails.md) for table selection or the [rain garden notebook](samples/rain-garden.md) for search and source view. The samples use invented content.

## Debian installation and upgrades

Build with `./build-deb.sh`, then run `sudo apt install ./mdview_1.0.0_all.deb` in the folder containing the package. This upgrades the existing `mdview` package. Close old windows and reopen MDViewer from Applications or your file manager. The launcher remains `mdview.desktop`.

Start with `mdview README.md`, `mdview --raw README.md` or `mdview --light README.md`. With no file, choose **Try an example** to explore the viewer. The default is Rendered in dark mode. Theme and zoom changes last for the current window.

## Keyboard shortcuts

| Action | Shortcut |
| --- | --- |
| Open a file | Ctrl+O |
| Reload from disk | Ctrl+R |
| Switch views | Ctrl+E |
| Toggle table wrapping in Rendered | Alt+Z |
| Rendered or Raw | Ctrl+1 or Ctrl+2 |
| Show or hide the heading outline | Ctrl+B |
| Find text in the active view | Ctrl+F |
| Next or previous match | Enter or Shift+Enter in Find, F3 or Shift+F3 |
| Close Find | Esc |
| Zoom in, out or reset | Ctrl++, Ctrl+− or Ctrl+0 |
| Select all or copy | Ctrl+A or Ctrl+C |
| Switch light and dark themes | Ctrl+T |
| Quit | Ctrl+Q |

Click a heading in the outline to jump to it. The outline opens automatically for documents with multiple headings when the window is wide enough. In narrow windows use the keyboard shortcuts to zoom. Switching views keeps the nearest document block in view where possible. Layout differences can shift the exact position.

## Selecting and copying text

Right-click in the document or press **Shift+F10** for the context menu. With text selected, **Copy** preserves that selection. **Find selection** looks up a short, single-line selection. Right-click links to open them or copy their address. The menu also offers Find, Select all and a switch between Raw and Rendered.

In a rendered table, these gestures work on any cell, including wrapped text and stacked fields.

| Selection | Gesture |
| --- | --- |
| Part of one cell | Drag from inside the cell |
| Full cell | Double-click |
| Row or adjacent rows | Shift+click or Shift+drag |
| Column or adjacent columns | Ctrl+click or Ctrl+drag |
| Entire table | Right-click → Select table |

Right-click another cell in the same table to **Add row** or **Add column** for a separate selection, or **Extend rows to here** or **Extend columns to here** for a continuous range. Use **Ctrl+C** or **Copy**. Copied cells are separated by tabs and rows by newlines, with blank fields preserved. Line breaks added by wrapping are omitted. Selecting a column includes its header once. To skip the header, right-click a cell and choose **Copy column values**.

Ordinary document selection still works outside tables and throughout Raw. Changing the view or reflowing a table clears the selection.

![A distance column selected in the island guide](store/screenshots/02-tables.png)

## Wide tables and code blocks

Rendered and Raw use the full document pane with 8 pixels of padding on each side. The pointer changes to a hand over horizontal scrollbars.

**Wrap** is on by default in Rendered. Long text wraps inside its own cell. Short fields keep their natural widths. MDViewer reserves at least 28 monospace character widths for each long column, plus two spaces between columns. The available width updates when you resize the window, zoom, or toggle the outline.

If those columns cannot fit, each row becomes a group of labeled fields. Labels sit next to values when they fit within 35% of the pane and leave enough room for the value. Otherwise they appear above the value. The grid returns when there is enough space.

Click **Wrap** or press **Alt+Z** to switch back to independent horizontal scrollbars for tables. Drag the scrollbar below a wide table or hold **Shift** and scroll the mouse wheel over its rows. Code blocks keep their horizontal scrollbars. Raw preserves the source text. The setting lasts for the current window.

## Reading Markdown

MDViewer supports headings, emphasis, strikethrough, nested lists, task checkboxes, block quotes, inline and block code, rules, plain-text tables and links. Click a local Markdown link to open it in MDViewer or a web link to open it in the browser. The renderer never fetches images or runs scripts. Images display as alt text and raw HTML remains plain text.

Raw shows decoded UTF-8 text with normalized newlines and no byte order mark. Long lines wrap visually. Search is literal and case-insensitive. Word and line counts use the source, so they include code and link targets.

## Build and test

Install the dependencies with `sudo apt install python3-tk python3-markdown-it python3-cairo`. Run these commands in the source directory.

```sh
/usr/bin/python3 mdview.py example.md
/usr/bin/python3 -m unittest -v
./build-deb.sh
```

Tests need a display. On a headless machine with Xvfb, run `xvfb-run -a /usr/bin/python3 -m unittest -v`. Use `sudo apt remove mdview` to uninstall.

## Performance checks

MDViewer draws button backgrounds with a large opaque center, caches icons for both themes and loads font variants on first use. Resizing reuses table measurements until zoom or the document changes. Tables that still fit can resize without rebuilding the document. Dense labeled rows are inserted in batches.

Run `/usr/bin/python3 benchmark.py path/to/document.md` from the source directory. The benchmark opens a read-only test window. It measures loading and displaying the file after the viewer is constructed, then reports the median of three hover, theme and resize operations. Measurements include pending table layout work. Compare the same file on the same display. These timings measure Tk event processing and exclude desktop compositor latency.

## Packaging and releases

The [build workflow](https://github.com/KhudadadKhawari/MDViewer/actions/workflows/build.yml) builds and tests each installable package, using Ubuntu 24.04 runners and separate Fedora 44 and Arch containers. The [release workflow](https://github.com/KhudadadKhawari/MDViewer/actions/workflows/release.yml) publishes those artifacts and their checksums to GitHub. After a GitHub release, the optional Launchpad workflow submits signed Ubuntu source packages if the maintainer has enabled it. Snap Store publication remains separate.

To publish a new version, update the version in the viewer, package definitions and download links. Push to main, wait for all four jobs to pass, then run **Publish GitHub release** on main with the numeric run ID from the successful push. The workflow accepts only a matching main commit and creates its version tag. The [release notes template](packaging/release.md) includes install and verification instructions.

### Snap builds

To build locally, set up [Snapcraft and a build provider](https://ubuntu.com/docs/snapcraft/8/tutorials/craft-a-snap/) and run `snapcraft pack` in the repository root. The snap command is `mdviewer`. The Debian package keeps the existing `mdview` command. Installing both can produce two launchers.

The strictly confined snap uses Tk through X11 or XWayland. Use ordinary files in your home folder. Hidden folders and removable drives may not be accessible. The reader never edits a document.

See the [publishing checklist](store/README.md) for the beta process and store assets. To reproduce the screenshots, install `xvfb xauth python3-gi gir1.2-gtk-3.0 fonts-ubuntu` alongside the runtime dependencies and run `tools/screenshots.sh`. It uses a private virtual display and only the three sample documents. Regenerate the icon with `tools/icon.sh` using `python3-gi-cairo gir1.2-rsvg-2.0`. The metadata check uses `desktop-file-utils` and `python3-yaml`.

## License

[MIT](LICENSE). Please use fictional examples when filing public issues.
