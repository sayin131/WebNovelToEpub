# WebNovel to EPUB

Turn web novels into clean, well-formatted **EPUB** files for your Kindle (via KOReader), phone or e-reader.
Click-to-run desktop app for **Windows, macOS and Linux**. It drives a real browser window, so it also works on sites protected by Cloudflare "verify you are human" checks.

> Inspired by [Novel-Grabber](https://github.com/Flameish/Novel-Grabber).

---

## ⚠️ Disclaimer & Warning

- **Most sites prohibit scraping of their content. Use at your own risk.** You are solely responsible for how you use this tool and for complying with the terms of service of any site you use it on.
- **Please use appropriate wait times** between chapters (the default delay is 2 seconds; increase it if a site is slow or rate-limits you). Do not hammer servers.
- **Downloaded chapters are for private use only.** Do not redistribute, publish or sell the generated EPUBs. The content belongs to its authors, translators and publishers.
- This project is provided "as is", without warranty of any kind. The author takes no responsibility for any consequences of its use, including blocked IP addresses or banned accounts.
- This tool does not bypass or break any security system; a human passes the site's verification in the visible browser window.

---

## Features

- Click-to-run app with a simple window: no terminal needed
- Works with Cloudflare-protected sites (you click the check once; the session is remembered)
- **Two ways to start:** the novel's main page (finds chapter 1 automatically) or any chapter URL
- Follows the "Next" button in the correct order, with a fallback to the next chapter number
- Extracts only the text: no ads, menus or comments
- EPUB output with a **cover image**, a **title + synopsis** page, a **clickable table of contents**, and justified, indented paragraphs
- Cover and synopsis can be added by hand or grabbed automatically from the novel page
- Remove unwanted lines (watermarks, ads) with simple filters
- **Stop & save** at any time; start at any chapter number to continue a novel
- **Library:** every novel you download is remembered with its **cover, name, website, synopsis, the last chapter you got and a history**. Open the Library tab, press a novel, and **continue exactly where you stopped**, adding the new chapters to the same EPUB
- Notices when you reached the latest chapter and later finds chapters the author has published since

---

## Requirements

**A web browser must be installed. The app does not include one.** It opens your own browser to pass the site's verification check.

| System | Browser needed |
|---|---|
| Windows | Google Chrome (https://www.google.com/chrome/) or Microsoft Edge (already installed on Windows) |
| macOS | Google Chrome |
| **Linux** | **Google Chrome, Microsoft Edge, or Chromium via Playwright: see the Linux steps below** |

The window also needs a desktop session (it can't run on a server without a screen).

### Linux: install a browser first

> ⚠️ **Linux users: do this before starting the app.** Without a supported browser the app stops with *"Could not start a browser"*.

**Option A (recommended): Google Chrome.** The app looks for the normal Chrome install.

```bash
# Debian / Ubuntu / Linux Mint (64-bit Intel/AMD)
wget https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
sudo apt install ./google-chrome-stable_current_amd64.deb

# Fedora / RHEL / openSUSE (64-bit Intel/AMD)
sudo dnf install https://dl.google.com/linux/direct/google-chrome-stable_current_x86_64.rpm

# Arch / Manjaro (AUR)
yay -S google-chrome
```

Check it worked: `google-chrome --version`

**Option B: Microsoft Edge.** Download the `.deb` or `.rpm` from https://www.microsoft.com/edge and install it the same way.

**Option C: Chromium through Playwright** (use this on ARM machines such as a Raspberry Pi, where Google Chrome isn't available). It works only when you run the app **from source** (section 2 or 3), not with the downloaded Linux binary:

```bash
source venv/bin/activate
playwright install chromium
sudo "$(which playwright)" install-deps chromium    # system libraries; skip if it says everything is installed
```

**Not supported:** Chromium or Chrome installed as a **Snap or Flatpak** (for example Ubuntu's default `chromium-browser`). The app can't find those. Install Chrome with Option A instead, or use Option C.

---

## 1. Easiest: download the app

1. Install a browser (see **Requirements** above). Windows/macOS: Google Chrome. **Linux: follow the Linux steps first.**
2. Go to the **[Releases](../../releases)** page and download the file for your system:

   | System | File |
   |---|---|
   | Windows | `WebNovelToEpub-Windows.zip` |
   | macOS (Apple Silicon: M1/M2/M3/M4) | `WebNovelToEpub-macOS-AppleSilicon.zip` |
   | Linux | `WebNovelToEpub-Linux.zip` |

3. Unzip it and double-click **WebNovelToEpub**.

**The app is not code-signed**, so your system will warn you the first time:

- **macOS:** *"WebNovelToEpub can't be opened because Apple cannot check it for malicious software."* → **Right-click the app → Open → Open**. If macOS still refuses, run this once in Terminal:
  `xattr -dr com.apple.quarantine /path/to/WebNovelToEpub.app`
  (or: *System Settings → Privacy & Security → "Open Anyway"*).
- **Windows:** *"Windows protected your PC"* → **More info → Run anyway**.
- **Linux:** install Chrome first (see Requirements), then `chmod +x WebNovelToEpub` and run it from a terminal or your file manager.

Intel Mac? Use option 2 below.

## 2. Run from source with a double-click launcher

Needs Python 3.10+ (with Tkinter) and Google Chrome.

1. Download or clone this repository.
2. Double-click:
   - **macOS:** `Start-Mac.command` (first time: right-click → Open. If it says permission denied, run `chmod +x Start-Mac.command` once)
   - **Windows:** `Start-Windows.bat`

The first run creates a private environment and installs what it needs (takes a minute); after that it starts instantly.

## 3. Run from the terminal

```bash
git clone https://github.com/sayin131/WebNovelToEpub.git
cd WebNovelToEpub

python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

python3 novel2epub_gui.py         # the app window
# or the command line:
python3 novel2epub.py "https://example.com/novel/some-novel/" -n 50 --title "Some Novel"
```

**Tkinter** (for the window) comes with the python.org installers. If you see `No module named '_tkinter'`:
Homebrew → `brew install python-tk@3.12` (match your Python version), Debian/Ubuntu → `sudo apt install python3-tk`.

---

## Using the app

1. Paste the **novel's main page URL** (or a chapter URL) and fill in the title and author.
2. Choose **Max chapters**. Optionally pick a **cover image**, paste a **synopsis**, set **Start at chapter #**.
3. Press **Start**. A browser window opens. **If a verification check appears, click it once and leave the window open.**
4. When it finishes, the EPUB is saved to the folder you chose, and the app offers to show it.

| Field | Meaning |
|---|---|
| **Start from** | *First chapter URL* follows Next from that chapter. *Novel page* finds the first chapter itself. (A main page pasted into the first option switches automatically.) |
| **Remove lines matching** | Comma-separated words or regexes; matching paragraphs are dropped (e.g. `visit novelsite, read at`) |
| **Delay (s)** | Pause between chapters. Be polite: 2-5 seconds |
| **Start at chapter #** | Novel page mode only. Blank = chapter 1 |
| **Cover image** | Optional JPG/PNG. WebP and other formats are converted automatically |
| **Synopsis** | Optional text shown at the start of the book |
| **Auto-grab checkbox** | If cover/synopsis are empty, try to take them from the novel page |
| **Stop & save** | Ends early but still writes the EPUB with what was downloaded |
| **Reset browser data** | Forgets the saved verification session (use it if the check gets stuck) |

### The Library

Every download is saved to the **Library** tab (untick *Save this novel to the Library* on the Download tab if you don't want that).

- Each novel is a card with its **cover**, **name**, **website**, the **last chapter** you downloaded, how many chapters you have and whether the end was reached.
- **Click a card** (or *Details…*) to see the synopsis, the exact link it will continue from, and the download history. From there you can open the website, open the EPUB, or show it in its folder.
- **Continue / Continue downloading** carries on from the saved "next chapter" link, so it works even after you pressed **Stop & save** in the middle. Choose how many chapters to fetch.
- By default the new chapters are **added to the same EPUB** (one book with all chapters and a combined table of contents). Untick *add to the existing EPUB* to get a separate file for just the new chapters.
- A novel that reached the end isn't "finished forever": **Continue** re-opens its last chapter and looks for a newer one.
- **Filter** and **Sort** (recently updated, recently added, title, website) help once the library grows.
- **Clear saved text** frees disk space (the library keeps the text of your chapters so a continued download can be added to the same book; without it, continued chapters become a separate file). **Remove from library** never deletes your EPUB files.

Where it lives (outside this project, private to you):
macOS `~/Library/Application Support/NovelToEpub/library` · Windows `%APPDATA%\NovelToEpub\library` · Linux `~/.local/share/NovelToEpub/library`.
It holds `library.json`, the covers, small thumbnails (they need Pillow, which is installed with the app) and your saved chapter text.

### Command-line options

```bash
python3 novel2epub.py "https://example.com/novel/some-novel/" -n 100 \
    --title "Some Novel" --author "Author" --cover cover.png --synopsis-file synopsis.txt
```

| Option | Description |
|---|---|
| `url` | Chapter URL or novel main page |
| `--toc URL` | Force novel-page mode |
| `-n, --count N` | Max chapters (default 50) |
| `--title`, `--author` | Book metadata |
| `-o, --output FILE` | Output path |
| `--delay SECONDS` | Wait between chapters (default 2) |
| `--remove REGEX` | Drop matching paragraphs (repeatable) |
| `--start N` | Start at chapter N (novel page mode) |
| `--cover FILE` | Cover image |
| `--synopsis TEXT` / `--synopsis-file FILE` | Synopsis |
| `--no-auto-meta` | Don't try to grab cover/synopsis from the novel page |
| `--list-library` | Show the novels in your library (id, website, chapters, last chapter) |
| `--continue TITLE_OR_ID` | Carry on where a novel in the library stopped (`-n` = how many chapters) |
| `--no-merge` | With `--continue`: write a separate EPUB instead of adding to the existing one |
| `--no-library` | Don't remember this download in the library |

---

## Reading on a Kindle (KOReader) or other devices

1. Connect the Kindle (jailbroken, with [KOReader](https://github.com/koreader/koreader)) by USB.
2. Copy the `.epub` into the `documents` folder.
3. Open it in KOReader. You can change font, margins and justification there.

The EPUB also works in Apple Books, Calibre, Kobo, Moon+ Reader, etc.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| "Could not start a browser" | Install Google Chrome (**Linux: see "Linux: install a browser first"**; Snap/Flatpak browsers are not detected) and close any browser windows opened earlier by this app |
| Stuck on "Cloudflare check…" | Click the checkbox in the browser window. If it spins forever, press **Reset browser data** and try again |
| "Could not get chapter text" | The check wasn't passed, or the site layout isn't recognised. Retry with a longer delay and open an issue with the log |
| Cover not used | Make sure it is a real image file. If you run from source, `pip install -r requirements.txt` includes Pillow, which converts WebP |
| Chapters in the wrong order / only one page | Use the novel's main page URL, or the **first** chapter, not a later chapter |
| Junk lines in the text | Add them to **Remove lines matching** |
| Browser shows an "unsupported command-line flag" bar | Harmless; it is how the app looks less like an automated browser |
| macOS / Windows warns about an unknown developer | See the notes in section 1 |
| Library cards show "No cover" | Give a cover image, or tick the auto-grab option, then download again. Thumbnails need Pillow (`pip install -r requirements.txt`) |
| "No new chapters yet" | You already have the latest chapter the site shows. Try again later |
| "…has no resume point yet" | That library entry has no downloaded chapter; start it again from the Download tab |
| Continued download isn't added to the old EPUB | The saved text was cleared, or the novel was recorded by an older version; the new chapters go into a separate EPUB |

Where the app stores its saved browser session:
macOS `~/Library/Application Support/NovelToEpub` · Windows `%APPDATA%\NovelToEpub` · Linux `~/.local/share/NovelToEpub`.

## How it works

1. Opens your installed Chrome (or Edge) through [Playwright](https://playwright.dev/python/) with a saved profile, so verification cookies are remembered.
2. For each chapter, finds the element holding the most paragraph text, takes its paragraphs and title, and finds the "Next" link.
3. Builds a valid EPUB 3 (with an EPUB 2 NCX fallback) using only the Python standard library.

Text extraction is heuristic (not tied to one site), so unusual layouts may need tweaks. Issues and pull requests are welcome.

---

## For developers: building the app

An app can only be built **on the system it is for**: the `.exe` on Windows, the `.app` on a Mac.

**Double-click build (easiest)**

- **Windows:** `Build-Windows.bat` -> `release/WebNovelToEpub-Windows.zip` (one `WebNovelToEpub.exe`)
- **macOS:** `Build-Mac.command` -> `release/WebNovelToEpub-macOS-<AppleSilicon|Intel>.zip` (`WebNovelToEpub.app`)

They create a private environment, install the requirements and PyInstaller, build, **start the finished app's built-in self-test** (checks that Playwright's driver, Pillow, the EPUB builder and the library are really inside), and open the `release` folder.

**From the terminal**

```bash
pip install -r requirements.txt -r requirements-build.txt
python build_app.py                 # add --smoke to run the self-test, --onedir for a folder build, --version v1.2.0
python build_app.py --dry-run       # just print the PyInstaller command
```

The icon (an open book) is drawn by `make_icon.py` during the build, so no image files are needed. The macOS app gets a friendly name, a version number and an ad-hoc signature.

**Automatic builds on GitHub:** push a version tag and the workflow builds the Windows, macOS (Apple Silicon) and Linux apps, runs the tests and the self-test on each, and attaches the zips to a Release:

```bash
git tag v1.0.0
git push --tags
```
The workflow file must be at **`.github/workflows/build.yml`** (GitHub ignores it anywhere else). You can also start it by hand from the **Actions** tab.

**Run the tests**

```bash
python tests/test_library.py     # library, continue / merge logic, command line
python tests/test_gui_stub.py    # the window, driven through a strict stand-in for Tk
python tests/test_build.py       # build tooling
```

Project layout:

```
novel2epub.py          core downloader + EPUB builder (also the command line)
library.py             the library: novels, covers, resume points, saved chapter text
novel2epub_gui.py      desktop window (Download + Library tabs; --selftest for built apps)
build_app.py           builds the .exe / .app / Linux binary with PyInstaller
make_icon.py           draws the app icon
Build-Mac.command      double-click build (macOS)
Build-Windows.bat      double-click build (Windows)
Start-Mac.command      double-click launcher (run from source, macOS)
Start-Windows.bat      double-click launcher (run from source, Windows)
requirements.txt       runtime dependencies
requirements-build.txt packaging dependency (PyInstaller)
tests/                 automated tests
.github/workflows/     automatic app builds
```

## Privacy & security

The saved browser session (cookies) and the library (which includes the text of the chapters you downloaded) are stored only on your computer, outside this repository. Never share those folders.

## License

Released under the [MIT License](LICENSE): free for anyone to use, copy, modify and share, including for commercial use, as long as the copyright notice is kept.

The license covers **this software only**. It does not give you any rights to the novels or other content you download with it, and it does not override the terms of service of any website. See the Disclaimer & Warning above.

Third-party libraries keep their own licenses (Playwright: Apache-2.0, Pillow: HPND, PyInstaller: GPL with a special exception that allows bundling apps under any license).
