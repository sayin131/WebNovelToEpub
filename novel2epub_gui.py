#!/usr/bin/env python3
"""GUI for WebNovel to EPUB.  Run:  python novel2epub_gui.py"""
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import library as library_mod
import novel2epub


def reveal(path):
    """Show the saved file in Finder / Explorer / the file manager."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", "-R", path])
        elif sys.platform.startswith("win"):
            subprocess.run(["explorer", "/select,", os.path.normpath(path)])
        else:
            subprocess.run(["xdg-open", os.path.dirname(path)])
    except Exception:
        pass


def open_file(path):
    """Open a file with the system's default app."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", path])
        elif sys.platform.startswith("win"):
            os.startfile(path)                                  # noqa: S606 (Windows only)
        else:
            subprocess.run(["xdg-open", path])
    except Exception:
        pass


def _check_tk():
    """Apple's built-in Python ships Tk 8.5, which draws blank windows on current macOS."""
    if sys.platform == "darwin" and tk.TkVersion < 8.6:
        msg = ("This Python uses an old Tk (%s) that shows blank windows on macOS.\n\n"
               "Install Python from python.org, or run:  brew install python@3.12 python-tk@3.12\n"
               "then recreate the virtual environment (delete the 'venv' folder) or use Start-Mac.command."
               % tk.TkVersion)
        if sys.stderr:
            print(msg, file=sys.stderr)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Unsupported Tk version", msg)
        except Exception:
            pass
        sys.exit(1)


def run_selftest():
    """Checks that everything the app needs is present. Used to verify a freshly built app:
    <app> --selftest [--selftest-file result.txt]"""
    import tempfile
    import zipfile
    lines, state = [], {"ok": True}

    def check(name, fn):
        try:
            detail = fn()
            lines.append(f"OK    {name}" + (f": {detail}" if detail else ""))
        except Exception as e:                                  # noqa: BLE001
            state["ok"] = False
            lines.append(f"FAIL  {name}: {e}")

    def playwright_driver():
        from playwright.sync_api import sync_playwright          # noqa: F401
        from playwright._impl._driver import compute_driver_executable
        exe = compute_driver_executable()
        parts = exe if isinstance(exe, (tuple, list)) else (exe,)
        missing = [str(x) for x in parts if not os.path.exists(str(x))]
        if missing:
            raise RuntimeError("driver file missing: " + ", ".join(missing))
        return "driver found"

    def pillow():
        from PIL import Image
        Image.new("RGB", (4, 4)).save(os.path.join(tempfile.mkdtemp(), "t.png"))
        return "can write PNG"

    def epub():
        d = tempfile.mkdtemp()
        path = os.path.join(d, "t.epub")
        novel2epub.build_epub(path, "Test", "Me", [("Chapter 1", ["Hello world."])])
        names = zipfile.ZipFile(path).namelist()
        if "OEBPS/ch0001.xhtml" not in names:
            raise RuntimeError("EPUB is missing its chapter")
        return "EPUB builder works"

    def lib():
        d = tempfile.mkdtemp()
        L = library_mod.Library(os.path.join(d, "lib"))
        chapter = {"title": "C1", "url": "https://x.test/c1", "paras": ["Text."]}
        entry = L.record_run(dict(title="Self Test", author="x", source_url="https://x.test/c1", mode="chapter",
                                  folder=d, remove=[], synopsis=None, cover_replace=False),
                             dict(new_chapters=[chapter], first_url=chapter["url"], next_url="https://x.test/c2",
                                  finished=False, output=os.path.join(d, "t.epub")))
        if not entry or L.load_chapters(entry["id"])[0]["paras"] != ["Text."]:
            raise RuntimeError("library did not keep what was saved")
        return "library works"

    def app_dir():
        d = novel2epub.app_data_dir()
        if not os.access(d, os.W_OK):
            raise RuntimeError(f"cannot write to {d}")
        return d

    check("tkinter", lambda: f"Tk {tk.TkVersion}")
    check("playwright", playwright_driver)
    check("pillow", pillow)
    check("epub builder", epub)
    check("library", lib)
    check("app data folder", app_dir)
    return state["ok"], lines


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("WebNovel to EPUB")
        # fit the window to the screen (a fixed tall window can be taller than a laptop screen)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(880, sw - 80), min(840, sh - 120)
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 4)}")
        self.minsize(720, 560)

        self.q = queue.Queue()
        self.stop_flag = threading.Event()
        self.worker = None
        self._imgs = []                    # keep PhotoImage objects alive

        try:
            self.lib = library_mod.Library()
            self.lib_error = ""
        except Exception as e:             # the app still works without a library
            self.lib, self.lib_error = None, str(e)

        # download tab
        self.mode = tk.StringVar(value="chapter")
        self.url = tk.StringVar()
        self.book_title = tk.StringVar()
        self.author = tk.StringVar(value="Unknown")
        self.count = tk.IntVar(value=50)
        self.delay = tk.DoubleVar(value=2.0)
        self.remove = tk.StringVar()
        self.start = tk.StringVar()
        self.cover = tk.StringVar()
        self.auto_cover = tk.BooleanVar(value=True)
        self.save_lib = tk.BooleanVar(value=True)
        self.output = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "Documents"))
        # library tab
        self.lib_filter = tk.StringVar()
        self.lib_sort = tk.StringVar(value="Recently updated")

        self._build()
        self.update_idletasks()
        self.lift()
        self.after(100, self._poll)

    # ------------------------------------------------------------ layout
    def _build(self):
        # the bottom area is packed first so it always stays visible
        b = ttk.Frame(self, padding=(10, 4))
        self.stop_btn = ttk.Button(b, text="Stop & save", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left", padx=4)
        self.reset_btn = ttk.Button(b, text="Reset browser data", command=self._reset)
        self.reset_btn.pack(side="left", padx=4)
        self.status = ttk.Label(b, text="Ready")
        self.status.pack(side="right", padx=4)
        self.bar = ttk.Progressbar(self, mode="determinate")
        self.log = ScrolledText(self, height=7, state="disabled", wrap="word")
        self.log.pack(side="bottom", fill="x", padx=14, pady=(0, 12))
        self.bar.pack(side="bottom", fill="x", padx=14, pady=6)
        b.pack(side="bottom", fill="x")

        self.nb = ttk.Notebook(self)
        self.nb.pack(side="top", fill="both", expand=True, padx=10, pady=(10, 0))
        t1 = ttk.Frame(self.nb, padding=10)
        t2 = ttk.Frame(self.nb)
        self.nb.add(t1, text="Download")
        self.nb.add(t2, text="Library")
        self._build_download(t1)
        self._build_library(t2)
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._on_tab())
        self._log("Requires Google Chrome (or Edge). A browser window will open: if a verification check "
                  "appears, click it once and leave the window open.")

    def _build_download(self, f):
        pad = {"padx": 8, "pady": 4}
        f.columnconfigure(1, weight=1)
        r = 0

        ttk.Label(f, text="Start from:").grid(row=r, column=0, sticky="w", **pad)
        m = ttk.Frame(f)
        m.grid(row=r, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(m, text="First chapter URL (follows Next)", variable=self.mode,
                        value="chapter").pack(side="left", padx=4)
        ttk.Radiobutton(m, text="Novel page (reads chapter list)", variable=self.mode,
                        value="toc").pack(side="left", padx=4)
        r += 1

        for label, var in (("URL:", self.url), ("Book title:", self.book_title), ("Author:", self.author),
                           ("Remove lines matching:", self.remove)):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", **pad)
            ttk.Entry(f, textvariable=var).grid(row=r, column=1, columnspan=2, sticky="ew", **pad)
            r += 1
        ttk.Label(f, text="(comma-separated; e.g.  lightnovelpub, read at)", foreground="gray").grid(
            row=r, column=1, columnspan=2, sticky="w", padx=8)
        r += 1

        ttk.Label(f, text="Max chapters:").grid(row=r, column=0, sticky="w", **pad)
        n = ttk.Frame(f)
        n.grid(row=r, column=1, sticky="w")
        ttk.Spinbox(n, from_=1, to=5000, textvariable=self.count, width=7).pack(side="left", padx=8)
        ttk.Label(n, text="Delay (s):").pack(side="left", padx=(16, 4))
        ttk.Spinbox(n, from_=0, to=30, increment=0.5, textvariable=self.delay, width=5).pack(side="left")
        r += 1

        ttk.Label(f, text="Start at chapter #:").grid(row=r, column=0, sticky="w", **pad)
        st = ttk.Frame(f)
        st.grid(row=r, column=1, sticky="w")
        ttk.Entry(st, textvariable=self.start, width=8).pack(side="left", padx=8)
        ttk.Label(st, text="(novel page mode only; blank = first chapter)", foreground="gray").pack(side="left")
        r += 1

        ttk.Label(f, text="Cover image:").grid(row=r, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.cover).grid(row=r, column=1, sticky="ew", **pad)
        ttk.Button(f, text="Browse…", command=self._browse_cover).grid(row=r, column=2, **pad)
        r += 1

        ttk.Label(f, text="Synopsis (optional):").grid(row=r, column=0, sticky="nw", **pad)
        self.synopsis = tk.Text(f, height=3, wrap="word")
        self.synopsis.grid(row=r, column=1, columnspan=2, sticky="ew", **pad)
        r += 1

        ttk.Checkbutton(f, text="If cover / synopsis are empty, try to grab them from the novel page",
                        variable=self.auto_cover).grid(row=r, column=1, columnspan=2, sticky="w", padx=8)
        r += 1
        ttk.Checkbutton(f, text="Save this novel to the Library (remember where I stopped)",
                        variable=self.save_lib).grid(row=r, column=1, columnspan=2, sticky="w", padx=8)
        r += 1

        ttk.Label(f, text="Save to folder:").grid(row=r, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.output).grid(row=r, column=1, sticky="ew", **pad)
        ttk.Button(f, text="Browse…", command=self._browse).grid(row=r, column=2, **pad)
        r += 1

        self.start_btn = ttk.Button(f, text="Start download", command=self._start)
        self.start_btn.grid(row=r, column=1, sticky="w", padx=8, pady=(10, 4))

    # ------------------------------------------------------------ library tab
    def _build_library(self, parent):
        top = ttk.Frame(parent, padding=(8, 8, 8, 4))
        top.pack(side="top", fill="x")
        ttk.Label(top, text="Filter:").pack(side="left")
        ttk.Entry(top, textvariable=self.lib_filter, width=24).pack(side="left", padx=6)
        ttk.Label(top, text="Sort:").pack(side="left", padx=(12, 4))
        self.sort_box = ttk.Combobox(top, textvariable=self.lib_sort, state="readonly", width=18,
                                     values=["Recently updated", "Recently added", "Title", "Website"])
        self.sort_box.pack(side="left")
        self.lib_count = ttk.Label(top, text="")
        self.lib_count.pack(side="right")
        self.lib_filter.trace_add("write", lambda *_a: self._refresh_library())
        self.sort_box.bind("<<ComboboxSelected>>", lambda _e: self._refresh_library())

        body = ttk.Frame(parent)
        body.pack(side="top", fill="both", expand=True)
        bg = ttk.Style().lookup("TFrame", "background") or None
        if bg:
            self.canvas = tk.Canvas(body, highlightthickness=0, background=bg)
        else:
            self.canvas = tk.Canvas(body, highlightthickness=0)
        sb = ttk.Scrollbar(body, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.cards = ttk.Frame(self.canvas)
        self._cards_win = self.canvas.create_window((0, 0), window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._cards_win, width=e.width))
        for w in (self.canvas, self.cards):
            w.bind("<Enter>", lambda _e: self._wheel_on())
            w.bind("<Leave>", lambda _e: self._wheel_off())

    def _wheel_on(self):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Button-4>", self._on_wheel)
        self.canvas.bind_all("<Button-5>", self._on_wheel)

    def _wheel_off(self):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_wheel(self, e):
        num, delta = getattr(e, "num", None), getattr(e, "delta", 0)
        if num == 4:
            step = -1
        elif num == 5:
            step = 1
        elif delta:
            step = -1 if delta > 0 else 1
        else:
            return
        self.canvas.yview_scroll(step, "units")

    def _on_tab(self):
        if self.nb.index(self.nb.select()) == 1:
            self._refresh_library()

    def _photo(self, path):
        if not path:
            return None
        try:
            img = tk.PhotoImage(file=path)
        except Exception:
            return None
        self._imgs.append(img)
        return img

    def _refresh_library(self):
        for child in list(self.cards.winfo_children()):
            child.destroy()
        self._imgs = []
        if self.lib is None:
            ttk.Label(self.cards, text="The library could not be opened:\n" + self.lib_error,
                      padding=20).pack(anchor="w")
            return
        sort = {"Recently updated": "updated", "Recently added": "added", "Title": "title",
                "Website": "site"}.get(self.lib_sort.get(), "updated")
        entries = self.lib.all(sort=sort, text=self.lib_filter.get())
        total = len(self.lib.novels)
        self.lib_count.configure(text=f"{len(entries)} of {total} novel{'s' if total != 1 else ''}")
        if not entries:
            msg = ("Your library is empty.\nDownload a novel (with 'Save this novel to the Library' ticked) "
                   "and it appears here, so you can continue later." if not total
                   else "No novel matches the filter.")
            ttk.Label(self.cards, text=msg, padding=20, justify="left").pack(anchor="w")
            return
        for e in entries:
            self._make_card(e)

    def _make_card(self, e):
        card = ttk.Frame(self.cards, padding=8, relief="groove", borderwidth=1)
        card.pack(fill="x", padx=8, pady=4)
        card.columnconfigure(1, weight=1)
        img = self._photo(self.lib.thumb(e)) if self.lib else None
        if img:
            cover = ttk.Label(card, image=img)
        else:
            cover = ttk.Label(card, text="No\ncover", width=12, anchor="center", relief="solid")
        cover.grid(row=0, column=0, rowspan=4, padx=(0, 12), sticky="n")

        lines = library_mod.summary_lines(e)
        widgets = [cover]
        title = ttk.Label(card, text=lines[0], font=("TkDefaultFont", 13, "bold"), wraplength=520)
        title.grid(row=0, column=1, sticky="w")
        widgets.append(title)
        for i, text in enumerate(lines[1:], start=1):
            lab = ttk.Label(card, text=text, wraplength=520)
            if i != 2:
                lab.configure(foreground="gray")
            lab.grid(row=i, column=1, sticky="w")
            widgets.append(lab)

        btns = ttk.Frame(card)
        btns.grid(row=0, column=2, rowspan=4, sticky="ne", padx=(10, 0))
        ttk.Button(btns, text="Continue", command=lambda nid=e["id"]: self._quick_continue(nid)).pack(fill="x", pady=2)
        ttk.Button(btns, text="Details…", command=lambda nid=e["id"]: self._show_details(nid)).pack(fill="x", pady=2)
        for w in widgets:                       # clicking the card opens its details
            w.bind("<Button-1>", lambda _ev, nid=e["id"]: self._show_details(nid))

    # ------------------------------------------------------------ details window
    def _show_details(self, nid):
        e = self.lib.get(nid) if self.lib else None
        if not e:
            return
        win = tk.Toplevel(self)
        win.title(e["title"])
        win.transient(self)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(800, sw - 100), min(680, sh - 120)
        win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 4)}")

        body = ttk.Frame(win, padding=12)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", anchor="n", padx=(0, 14))
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)

        img = self._photo(self.lib.thumb(e, library_mod.THUMB_LARGE))
        if img:
            ttk.Label(left, image=img).pack()
        else:
            ttk.Label(left, text="No cover", width=22, anchor="center", relief="solid").pack(ipady=60)

        ttk.Label(right, text=e["title"], font=("TkDefaultFont", 15, "bold"), wraplength=480).pack(anchor="w")
        facts = ttk.Frame(right)
        facts.pack(fill="x", pady=(6, 4))
        who = e.get("author") if e.get("author") not in (None, "", "Unknown") else "-"
        rows = [("Author", who), ("Website", e.get("site") or "-"),
                ("Status", library_mod.status_text(e)),
                ("Last chapter", e.get("last_title") or "-"),
                ("Downloaded", f"{e.get('chapters_total', 0)} chapters"),
                ("Added / updated", f"{e.get('added', '-')}  /  {e.get('updated', '-')}")]
        if e.get("next_url"):
            rows.append(("Continues at", e["next_url"]))
        for i, (k, v) in enumerate(rows):
            ttk.Label(facts, text=k + ":", foreground="gray").grid(row=i, column=0, sticky="nw", padx=(0, 8))
            ttk.Label(facts, text=v, wraplength=400).grid(row=i, column=1, sticky="w")

        links = ttk.Frame(right)
        links.pack(fill="x", pady=(4, 0))
        site_url = e.get("series_url") or e.get("source_url")
        if site_url:
            ttk.Button(links, text="Open website",
                       command=lambda: webbrowser.open(site_url)).pack(side="left", padx=(0, 6))
        epub = e.get("epub_path")
        if epub and os.path.exists(epub):
            ttk.Button(links, text="Open EPUB", command=lambda: open_file(epub)).pack(side="left", padx=(0, 6))
            ttk.Button(links, text="Show in folder", command=lambda: reveal(epub)).pack(side="left", padx=(0, 6))

        ttk.Label(right, text="Synopsis").pack(anchor="w", pady=(10, 0))
        syn = tk.Text(right, height=6, wrap="word")
        syn.insert("1.0", e.get("synopsis") or "(no synopsis saved)")
        syn.configure(state="disabled")
        syn.pack(fill="both", expand=True)

        ttk.Label(right, text="History").pack(anchor="w", pady=(8, 0))
        hist = tk.Text(right, height=4, wrap="none")
        for hrow in e.get("history", [])[:12]:
            hist.insert("end", f"{hrow.get('when', '')}   {hrow.get('count', 0)} chapters   "
                               f"{hrow.get('first', '')}  ->  {hrow.get('last', '')}\n")
        if not e.get("history"):
            hist.insert("end", "(nothing yet)")
        hist.configure(state="disabled")
        hist.pack(fill="x")

        # continue
        cont = ttk.Frame(right)
        cont.pack(fill="x", pady=(10, 0))
        ttk.Label(cont, text="Download next").pack(side="left")
        count_var = tk.IntVar(value=int(self.count.get() or 50))
        ttk.Spinbox(cont, from_=1, to=5000, textvariable=count_var, width=6).pack(side="left", padx=6)
        ttk.Label(cont, text="chapters").pack(side="left")
        has_cache = self.lib.cache_size(nid) > 0
        merge_var = tk.BooleanVar(value=has_cache)
        ttk.Checkbutton(cont, text="add to the existing EPUB", variable=merge_var,
                        state="normal" if has_cache else "disabled").pack(side="left", padx=12)
        ttk.Button(cont, text="Continue downloading",
                   command=lambda: (win.destroy(), self._continue(nid, count_var.get(), merge_var.get()))
                   ).pack(side="right")

        foot = ttk.Frame(right)
        foot.pack(fill="x", pady=(10, 0))
        if has_cache:
            ttk.Button(foot, text=f"Clear saved text ({human_size(self.lib.cache_size(nid))})",
                       command=lambda: self._clear_text(win, nid)).pack(side="left")
        ttk.Button(foot, text="Remove from library", command=lambda: self._remove(win, nid)).pack(side="left", padx=8)
        ttk.Button(foot, text="Close", command=win.destroy).pack(side="right")

    def _clear_text(self, win, nid):
        if messagebox.askyesno("Clear saved text",
                               "This frees disk space, but later downloads can no longer be added to the "
                               "existing EPUB (they become a separate file). Your EPUB files are not touched.\n\n"
                               "Continue?"):
            self.lib.clear_chapters(nid)
            win.destroy()
            self._show_details(nid)

    def _remove(self, win, nid):
        e = self.lib.get(nid)
        if e and messagebox.askyesno("Remove from library",
                                     f"Remove '{e['title']}' from the library?\n\n"
                                     "Your EPUB files are not deleted."):
            self.lib.delete(nid)
            win.destroy()
            self._refresh_library()

    # ------------------------------------------------------------ actions
    def _browse(self):
        d = filedialog.askdirectory(initialdir=self.output.get() or ".")
        if d:
            self.output.set(d)

    def _browse_cover(self):
        p = filedialog.askopenfilename(title="Choose cover image",
                                       filetypes=[("Images", "*.jpg *.jpeg *.png *.webp")])
        if p:
            self.cover.set(p)

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _busy(self):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Busy", "A download is running. Wait for it to finish (or press Stop) first.")
            return True
        return False

    def _start(self):
        if self._busy():
            return
        url = self.url.get().strip()
        if not url.startswith("http"):
            messagebox.showerror("Missing URL", "Enter a URL starting with http:// or https://")
            return
        title = self.book_title.get().strip() or "Web Novel"
        folder = self.output.get().strip() or "."
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, novel2epub.slug(title) + ".epub")
        removes = [x.strip() for x in self.remove.get().split(",") if x.strip()]
        kw = dict(
            url=url if self.mode.get() == "chapter" else None,
            toc=url if self.mode.get() == "toc" else None,
            count=max(1, int(self.count.get())), title=title,
            author=self.author.get().strip() or "Unknown",
            output=out, delay=float(self.delay.get()), remove=removes,
            start=int(self.start.get()) if self.start.get().strip().isdigit() else None,
            cover_path=self.cover.get().strip() or None,
            synopsis=self.synopsis.get("1.0", "end").strip() or None,
            auto_meta=bool(self.auto_cover.get()),
        )
        params = dict(record=bool(self.save_lib.get()) and self.lib is not None, title=title,
                      author=kw["author"], source_url=url, mode=self.mode.get(), folder=folder,
                      remove=removes, synopsis=kw["synopsis"], cover_replace=bool(kw["cover_path"]))
        self._launch(kw, params, kw["count"])

    def _quick_continue(self, nid):
        e = self.lib.get(nid)
        if e:
            self._continue(nid, int(self.count.get() or 50), self.lib.cache_size(nid) > 0)

    def _continue(self, nid, count, merge):
        if self._busy() or not self.lib:
            return
        e = self.lib.get(nid)
        if not e:
            return
        try:
            kw, params = self.lib.continue_kwargs(e, count=max(1, int(count)), delay=float(self.delay.get()),
                                                  merge=bool(merge))
        except ValueError as ex:
            messagebox.showinfo("Cannot continue", str(ex))
            return
        self._log(f"Continuing '{e['title']}' ...")
        self._launch(kw, params, kw["count"])

    def _launch(self, kw, params, total):
        self.stop_flag.clear()
        self.bar.configure(value=0, maximum=total)
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status.configure(text="Working…")
        self.worker = threading.Thread(target=self._run, args=(kw, params), daemon=True)
        self.worker.start()

    def _run(self, kw, params):
        res = {}
        try:
            out = novel2epub.download(
                log=lambda m: self.q.put(("log", m)),
                should_stop=self.stop_flag.is_set,
                on_progress=lambda d, t: self.q.put(("progress", (d, t))),
                result=res, **kw)
        except Exception as e:
            self.q.put(("log", f"Error: {e}"))
            out = None
        entry = None
        if params.get("record") and self.lib is not None:
            try:
                entry = self.lib.record_run(params, res)
                if entry and res.get("new_chapters"):
                    self.q.put(("log", f"Library: '{entry['title']}' now has {entry['chapters_total']} chapters"
                                       f"{' (finished)' if entry.get('finished') else ''}."))
            except Exception as e:
                self.q.put(("log", f"(Could not update the library: {e})"))
        self.q.put(("done", (out, entry, res)))

    def _reset(self):
        if self._busy():
            return
        if messagebox.askyesno("Reset browser data",
                               "This forgets the saved Cloudflare session.\n"
                               "Use it if the verification gets stuck. Your library is not affected. Continue?"):
            novel2epub.reset_browser_data()
            self._log("Browser data reset. You may need to pass the verification again.")

    def _stop(self):
        self.stop_flag.set()
        self.stop_btn.configure(state="disabled")
        self.status.configure(text="Stopping…")

    def _poll(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self._log(val)
                elif kind == "progress":
                    done, total = val
                    self.bar.configure(maximum=total, value=done)
                    self.status.configure(text=f"{done} / {total} chapters")
                elif kind == "done":
                    out, entry, res = val
                    self.start_btn.configure(state="normal")
                    self.stop_btn.configure(state="disabled")
                    if out:
                        self.status.configure(text="Done")
                        msg = f"Saved to:\n{out}"
                        if entry:
                            msg += f"\n\nLibrary: {entry['title']} ({entry['chapters_total']} chapters)"
                        if messagebox.askyesno("Saved", msg + "\n\nShow it in the folder?"):
                            reveal(out)
                    elif res.get("finished"):
                        self.status.configure(text="Up to date")
                        messagebox.showinfo("Up to date", "No new chapters yet.")
                    else:
                        self.status.configure(text="Finished (nothing saved)")
                    if self.lib is not None and self.nb.index(self.nb.select()) == 1:
                        self._refresh_library()
        except queue.Empty:
            pass
        self.after(100, self._poll)


if __name__ == "__main__":
    if "--selftest" in sys.argv:                  # no window: just prove the app is complete
        ok_, lines_ = run_selftest()
        text_ = "\n".join(lines_) + ("\nSELFTEST OK\n" if ok_ else "\nSELFTEST FAILED\n")
        if "--selftest-file" in sys.argv:
            with open(sys.argv[sys.argv.index("--selftest-file") + 1], "w", encoding="utf-8") as fh_:
                fh_.write(text_)
        if sys.stdout:
            print(text_)
        sys.exit(0 if ok_ else 1)
    _check_tk()
    try:
        App().mainloop()
    except Exception:
        import traceback
        err = traceback.format_exc()
        if sys.stderr:
            print(err, file=sys.stderr)
        try:
            messagebox.showerror("WebNovel to EPUB could not start", err[-900:])
        except Exception:
            pass
        sys.exit(1)
