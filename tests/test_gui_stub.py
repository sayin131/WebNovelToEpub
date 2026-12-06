"""Drives novel2epub_gui.py through a strict Tk stand-in: builds the window, fills the library tab,
opens a details window, continues a download, removes a novel."""
import io, os, shutil, sys, tempfile, threading, types
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
sys.modules["playwright"] = types.ModuleType("playwright")
pw = types.ModuleType("playwright.sync_api"); pw.sync_playwright = None; sys.modules["playwright.sync_api"] = pw
import tk_stub
tk, mb = tk_stub.install()
from PIL import Image
import library as L, novel2epub as n

n_ok = 0
def ok(c, msg):
    global n_ok
    print(("PASS " if c else "FAIL ") + msg)
    if not c: sys.exit(1)
    n_ok += 1

TMP = tempfile.mkdtemp(); ROOT = os.path.join(TMP, "lib"); L.default_root = lambda: ROOT
def cover(fmt, color):
    b = io.BytesIO(); Image.new("RGB", (300, 450), color).save(b, fmt); return b.getvalue(), fmt.lower().replace("jpeg", "jpg")
def chap(i, base): return {"title": f"Chapter {i}", "url": f"{base}{i}", "paras": [f"Line {i}. " * 40]}
lib = L.Library(ROOT)
def add(title, site, nchap, cov, finished=False):
    base = f"https://{site}/{title.lower().replace(' ', '-')}/chapter-"
    os.makedirs(os.path.join(TMP, "books"), exist_ok=True)
    res = dict(new_chapters=[chap(i, base) for i in range(1, nchap + 1)], first_url=base + "1", next_url=None if finished else base + str(nchap + 1),
               finished=finished, series_url=f"https://{site}/{title.lower().replace(' ', '-')}", cover=cov, synopsis=f"The story of {title}.",
               output=os.path.join(TMP, "books", title.replace(" ", "_") + ".epub"))
    open(res["output"], "w").write("epub")
    return lib.record_run(dict(title=title, author="Some Author", source_url=base + "1", mode="chapter", folder=os.path.join(TMP, "books"), remove=["ads"], synopsis=None, cover_replace=False), res)
e1 = add("Alpha Tale", "alpha.example", 5, cover("JPEG", (200, 30, 30)))
e2 = add("Beta Story", "beta.example", 3, cover("PNG", (30, 30, 200)), finished=True)
e3 = add("Gamma Nocover", "gamma.example", 2, None)

import novel2epub_gui as G
G.reveal = lambda p: None; G.open_file = lambda p: None; G.webbrowser.open = lambda u: None   # never launch real apps

# ---------------------------------------------------------------- window builds
app = G.App()
ok(app.nb.tabs and len(app.nb.tabs) == 2, "window builds: Download and Library tabs (no geometry-manager or option errors)")
ok(tk_stub.find(app, "Button", "Start download") and tk_stub.find(app, "Checkbutton", "Save this novel to the Library (remember where I stopped)"), "download tab has Start and 'Save to Library'")
ok(app.save_lib.get() is True, "'Save to Library' is ticked by default")

def select_tab(i):
    app.nb.select(i); app._on_tab()
select_tab(1)
cards = [c for c in app.cards.children]
ok(len(cards) == 3 and app.lib_count.kw["text"] == "3 of 3 novels", "library tab shows one card per novel")
titles = [tk_stub.find(c, "Label")[1].kw["text"] for c in cards]
ok(titles[0] in ("Gamma Nocover", "Beta Story", "Alpha Tale") and set(titles) == {"Alpha Tale", "Beta Story", "Gamma Nocover"}, "cards carry the novel names: " + ", ".join(titles))
imgs_cards = [c for c in cards if any("image" in w.kw for w in tk_stub.find(c, "Label"))]
ok(len(imgs_cards) == 2 and len(app._imgs) == 2, "cover thumbnails (PNG) shown for the 2 novels that have a cover; placeholder for the other")
no_cover = [c for c in cards if not any("image" in w.kw for w in tk_stub.find(c, "Label"))][0]
ok(any(w.kw.get("text") == "No\ncover" for w in tk_stub.find(no_cover, "Label")), "novel without a cover gets a 'No cover' box")
text_all = " | ".join(w.kw.get("text", "") for c in cards for w in tk_stub.find(c, "Label"))
ok("alpha.example" in text_all and "beta.example" in text_all and "Last chapter: Chapter 5" in text_all and "Finished" in text_all and "In progress" in text_all, "cards show website, last chapter, progress and status")
ok(all("<Button-1>" in w.bindings for c in cards for w in tk_stub.find(c, "Label")), "clicking a card (cover or text) is wired to open its details")

# filter + sort
app.lib_filter.set("beta"); ok(len(app.cards.children) == 1 and app.lib_count.kw["text"] == "1 of 3 novels", "filter by name/website")
app.lib_filter.set("zzz"); ok("No novel matches" in tk_stub.find(app.cards, "Label")[0].kw["text"], "filter with no match says so")
app.lib_filter.set(""); app.lib_sort.set("Title"); app._refresh_library()
ok([tk_stub.find(c, "Label")[1].kw["text"] for c in app.cards.children] == ["Alpha Tale", "Beta Story", "Gamma Nocover"], "sort by title")
app._on_wheel(types.SimpleNamespace(num=5, delta=0)); app._on_wheel(types.SimpleNamespace(num=None, delta=120)); ok(app.canvas.scrolled == (-1, "units"), "mouse wheel scrolls the list (Windows/mac/Linux events)")

# ---------------------------------------------------------------- details window
n_top_before = len([w for w in app.children if w.kind == "Toplevel"])
app._show_details(e1["id"])
top = [w for w in app.children if w.kind == "Toplevel"][-1]
alltext = " | ".join(str(w.kw.get("text", "")) for w in tk_stub.walk(top))
ok("Alpha Tale" in alltext and "alpha.example" in alltext and "5 chapters" in alltext and "Continues at" in alltext and "chapter-6" in alltext, "details window: title, website, progress and the exact link it will continue from")
syn = [w for w in tk_stub.find(top, "Text") if "story of Alpha" in w.text]
ok(syn, "details window shows the saved synopsis")
hist = [w for w in tk_stub.find(top, "Text") if "5 chapters" in w.text and "Chapter 1" in w.text]
ok(hist, "details window shows the download history")
ok(tk_stub.find(top, "Button", "Open website") and tk_stub.find(top, "Button", "Open EPUB") and tk_stub.find(top, "Button", "Continue downloading") and tk_stub.find(top, "Button", "Remove from library"), "details window buttons: website, EPUB, continue, remove")
chk = tk_stub.find(top, "Checkbutton", "add to the existing EPUB")[0]
ok(chk.kw["state"] == "normal", "'add to the existing EPUB' is available because the text was saved")
ok(any("Clear saved text" in str(b.kw.get("text")) for b in tk_stub.find(top, "Button")), "'Clear saved text' offers to free the space")

# ---------------------------------------------------------------- continue from the details window
seen = {}
def fake_download(**kw):
    seen.update(kw)
    res = kw["result"]; base = "https://alpha.example/alpha-tale/chapter-"
    kw["log"]("Fake: downloading")
    kw["on_progress"](2, kw["count"])
    res.update(new_chapters=[chap(6, base), chap(7, base)], first_url=base + "6", last_url=base + "7", last_title="Chapter 7",
               next_url=base + "8", finished=False, series_url=None, cover=None, synopsis="", output=kw["output"])
    return kw["output"]
n.download = fake_download
mb.calls.clear()
cont = tk_stub.find(top, "Button", "Continue downloading")[0]
spin = tk_stub.find(top, "Spinbox")[0]; spin.kw["textvariable"].set(2)
cont.kw["command"]()
app.worker.join(timeout=10); app._poll(); app._poll()
ok(seen["url"].endswith("chapter-6") and seen["count"] == 2 and len(seen["prior_chapters"]) == 5 and seen["output"].endswith("Alpha_Tale.epub"), "continue starts at the saved link, 2 chapters, with the 5 saved chapters before them in the same EPUB")
ok(seen["title"] == "Alpha Tale" and seen["author"] == "Some Author" and seen["remove"] == ["ads"] and seen["cover_path"] and seen["auto_meta"] is False, "title, author, filters and cover carried over")
lib.load()                      # the window used its own Library object; re-read the file
e1b = lib.get(e1["id"])
ok(e1b["chapters_total"] == 7 and e1b["last_title"] == "Chapter 7" and e1b["next_url"].endswith("chapter-8"), "library updated after the continued download (7 chapters, next = chapter 8)")
ok(any(c[0] == "askyesno" and "Saved to" in c[2] and "Library: Alpha Tale (7 chapters)" in c[2] for c in mb.calls), "done-message names the library entry")
ok(app.start_btn.kw["state"] == "normal" and app.stop_btn.kw["state"] == "disabled" and app.status.kw["text"] == "Done", "buttons and status reset after the run")

# ---------------------------------------------------------------- quick continue from a card; 'no new chapters'
def fake_nothing(**kw):
    kw["result"].update(new_chapters=[], finished=True, next_url=None, first_url=None, series_url=None, cover=None, synopsis="", output=None)
    return None
n.download = fake_nothing; mb.calls.clear()
app._quick_continue(e2["id"]); app.worker.join(timeout=10); app._poll()
ok(any(c[0] == "showinfo" and c[1] == "Up to date" for c in mb.calls) and app.status.kw["text"] == "Up to date", "continue on a finished novel with nothing new -> 'Up to date' message")
lib.load(); ok(lib.get(e2["id"]).get("checked"), "the check is recorded in the library")

# ---------------------------------------------------------------- guard rails
n.download = lambda **kw: (_ for _ in ()).throw(RuntimeError("boom"))
app._quick_continue(e3["id"]); app.worker.join(timeout=10); app._poll()
ok(any("Error: boom" in app.log.text for _ in [0]) and app.start_btn.kw["state"] == "normal", "a crash inside the download is logged and the window recovers")
blocker = threading.Event(); app.worker = threading.Thread(target=blocker.wait, daemon=True); app.worker.start(); mb.calls.clear()
app._continue(e1["id"], 5, True); ok(any(c[1] == "Busy" for c in mb.calls), "starting a second download while one runs is refused politely")
blocker.set(); app.worker.join()

# ---------------------------------------------------------------- Download tab records into the library
app.url.set("https://delta.example/novel/delta-saga/chapter-1"); app.book_title.set("Delta Saga"); app.output.set(os.path.join(TMP, "out"))
def fake_new(**kw):
    base = "https://delta.example/novel/delta-saga/chapter-"
    kw["result"].update(new_chapters=[chap(1, base), chap(2, base)], first_url=base + "1", next_url=base + "3", finished=False, series_url=None, cover=None, synopsis="", output=kw["output"])
    return kw["output"]
n.download = fake_new; app._start(); app.worker.join(timeout=10); app._poll()
lib.load(); dn = [x for x in lib.novels if x["title"] == "Delta Saga"]
ok(dn and dn[0]["site"] == "delta.example" and dn[0]["chapters_total"] == 2 and dn[0]["next_url"].endswith("chapter-3"), "a normal download is saved to the library (site, chapters, resume link)")
app.save_lib.set(False); app.book_title.set("Not Saved"); app._start(); app.worker.join(timeout=10); app._poll()
lib.load(); ok(not [x for x in lib.novels if x["title"] == "Not Saved"], "with 'Save to Library' unticked nothing is recorded")
app.url.set("not a url"); mb.calls.clear(); app._start(); ok(mb.calls and mb.calls[-1][0] == "showerror", "invalid URL is rejected before anything starts")

# ---------------------------------------------------------------- remove + clear text
app._show_details(e3["id"]); top3 = [w for w in app.children if w.kind == "Toplevel"][-1]
mb.answer = True; tk_stub.find(top3, "Button", "Remove from library")[0].kw["command"]()
lib.load(); ok(lib.get(e3["id"]) is None and not top3.alive, "remove from library deletes the entry and closes the window")
ok(os.path.exists(e2["epub_path"]) and os.path.exists(e1["epub_path"]), "removing never deletes EPUB files")
app._show_details(e2["id"]); top2 = [w for w in app.children if w.kind == "Toplevel"][-1]
clear = [b for b in tk_stub.find(top2, "Button") if "Clear saved text" in str(b.kw.get("text"))][0]; clear.kw["command"]()
ok(lib.cache_size(e2["id"]) == 0, "clear saved text frees the cache")
top2b = [w for w in app.children if w.kind == "Toplevel"][-1]
ok(tk_stub.find(top2b, "Checkbutton", "add to the existing EPUB")[0].kw["state"] == "disabled", "after clearing, 'add to the existing EPUB' is disabled (never overwrites with partial book)")

# ---------------------------------------------------------------- library unavailable
RealLibrary = L.Library
L.Library = lambda *a, **k: (_ for _ in ()).throw(PermissionError("read-only disk"))
app2 = G.App(); app2.nb.select(1); app2._on_tab()
ok(app2.lib is None and "read-only disk" in tk_stub.find(app2.cards, "Label")[0].kw["text"], "if the library cannot be opened the app still starts and explains why")
L.Library = RealLibrary
# ---------------------------------------------------------------- --selftest (used to verify built apps)
ok_, lines_ = G.run_selftest()
txt = "\n".join(lines_)
ok(any(l.startswith("OK    epub builder") for l in lines_) and any(l.startswith("OK    library") for l in lines_) and any(l.startswith("OK    pillow") for l in lines_), "selftest: EPUB builder, library and Pillow checks pass")
ok(any(l.startswith("FAIL  playwright") for l in lines_) and ok_ is False, "selftest: a missing Playwright driver is reported as a failure (here Playwright is only a stand-in)")
shutil.rmtree(TMP, ignore_errors=True)
print(f"\nGUI STUB TESTS PASSED ({n_ok} checks)")
