Read Markdown in rendered or raw view, jump to headings, search, switch themes and copy rows or columns from responsive tables. MDViewer opens documents read-only.

### Pick one package

Download the file for your system under **Assets**. Run the matching command in the download folder.

| System | Install |
| --- | --- |
| Ubuntu or Debian | `sudo apt install ./mdview_@VERSION@_all.deb` |
| Fedora | `sudo dnf install ./mdviewer-@VERSION@-1.noarch.rpm` |
| Arch Linux | `sudo pacman -U ./mdviewer-@VERSION@-1-any.pkg.tar.zst` |
| Linux with snapd on x86-64 | `sudo snap install --dangerous ./mdviewer_@VERSION@_amd64.snap` |

The Debian package upgrades the existing `mdview` installation. The native packages use the distribution's Python 3.10+ and libraries. Open **MDViewer** from Applications or use `mdview` in a terminal. The Snap command is `mdviewer`.

These are project builds distributed via GitHub. The local Snap is strictly confined and has no Snap Store assertion. The `--dangerous` flag skips the Store signature check. Local installations do not get automatic store updates.

### Verify your download

Download **SHA256SUMS** alongside your package and run `sha256sum --ignore-missing -c SHA256SUMS`. Confirm that your filename appears with **OK**. All four files were built and launch-tested in [GitHub Actions](https://github.com/KhudadadKhawari/MDViewer/actions/runs/@RUN@).
