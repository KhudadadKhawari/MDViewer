# Ubuntu App Center release checklist

## Before submitting

1. Sign in to the [Snap Store dashboard](https://snapcraft.io/account) using the Ubuntu One account that should own the listing. Complete the publisher profile and any agreements it shows.
2. Register **mdviewer** in the [name registration form](https://snapcraft.io/register-snap). This is a permanent identifier. A public search cannot confirm availability. The display title is **MDViewer**. If the name is unavailable, change the packaging and rebuild before uploading.
3. Open [Test and package](https://github.com/KhudadadKhawari/MDViewer/actions/workflows/build.yml) on the reviewed main commit. Download the successful **mdviewer-snap-amd64** artifact, extract the ZIP and use the resulting .snap. Alternatively, use the tested .snap from the corresponding [GitHub release](https://github.com/KhudadadKhawari/MDViewer/releases). The GitHub workflows do not upload to the Snap Store.
4. Install Snapcraft if needed with `sudo snap install snapcraft --classic`. Run `snapcraft login` as your normal user. Keep publisher credentials on your machine.

## Beta

From the directory containing the extracted package, upload a beta for testers. This makes the beta available to others if the snap is public. Use private visibility during testing if necessary.

```sh
snapcraft upload --release=beta mdviewer_1.0.0_amd64.snap
snapcraft revisions mdviewer
```

Review the Store checks and record the assigned revision number. On a separate Ubuntu desktop or a test VM, install with `sudo snap install mdviewer --beta`. This avoids a duplicate launcher on systems with the Debian package. Verify these behaviors before release.

- Start from Applications, open the bundled example and switch themes.
- Open a sample from Documents, from Files using Open With and from the command line. Verify the file is unchanged after reading.
- Switch between Raw and Rendered, zoom, search and follow the outline.
- Check table wrapping, horizontal scrolling, the context menu and copying a column into a spreadsheet.
- Test the default Ubuntu Wayland session with XWayland. Verify access to non-hidden files in your home folder and check how inaccessible files are reported.
- Verify an upgrade on a test install with a subsequent beta revision.

## Listing

Use the title, summary, description, license and project links in [snapcraft.yaml](../snap/snapcraft.yaml). Choose **Productivity** if available. Use the [512 px icon](../snap/gui/mdviewer.png) and the screenshots below in order. All texts and data are fictional.

| Image | Suggested caption |
| --- | --- |
| [01](screenshots/01-reading.png) | Read a field guide with an outline, task list and table in dark mode. |
| [02](screenshots/02-tables.png) | Select a single column while the surrounding text wraps. |
| [03](screenshots/03-source.png) | Check the original Markdown without leaving the reader. |
| [04](screenshots/04-search.png) | Find a word across headings, paragraphs, tables and code. |

MDViewer reads local files without editing them. It has no analytics or account requirement. It does not fetch embedded images. Clicking a web link asks the desktop to open it in the browser. The snap requests desktop integration, X11 and access to ordinary files in the user's home directory. The home interface can allow writes even though the reader does not edit documents.

## Release

Once the beta passes and the listing is complete, set the visibility to **Public** and promote that same revision in the dashboard or with the command below. Replace REVISION with the number from the Store.

```sh
snapcraft release mdviewer REVISION stable
snapcraft status mdviewer
```

Verify the publisher, version and screenshots in Ubuntu App Center and install from stable on a clean desktop. For later updates, bump the version in the application and both package definitions, run the checks, upload a new beta and promote the tested revision. To recover from a regression, release the last known good revision to stable.

[Canonical registration guide](https://ubuntu.com/docs/snapcraft/9/how-to/publishing/register-a-snap/) · [Release management](https://ubuntu.com/docs/snapcraft/9/how-to/publishing/manage-revisions-and-releases/) · [Store listing guide](https://snapcraft.io/about/listing)
