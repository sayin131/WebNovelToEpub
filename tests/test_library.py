import sys, types, os, io, json, gzip, shutil, zipfile, tempfile, time
import xml.etree.ElementTree as ET
sys.modules['playwright'] = types.ModuleType('playwright')
pw = types.ModuleType('playwright.sync_api'); pw.sync_playwright = None; sys.modules['playwright.sync_api'] = pw
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import novel2epub as n, library as L
from PIL import Image

ok_count = 0
def ok(c, msg):
    global ok_count
    print(("PASS " if c else "FAIL ") + msg)
    if not c: sys.exit(1)
    ok_count += 1

def png(w=300, h=450, color=(200, 40, 40), fmt="PNG"):
    b = io.BytesIO(); Image.new("RGB", (w, h), color).save(b, fmt); return b.getvalue()

TMP = tempfile.mkdtemp(); ROOT = os.path.join(TMP, "lib")
lib = L.Library(ROOT)

# ---------------------------------------------------------------- helpers
ok(L.guess_title("https://lightnovelworld.net/the-regressor-and-the-blind-saint-chapter-1/") == "The Regressor And The Blind Saint", "guess_title from '<slug>-chapter-N' url")
ok(L.guess_title("https://site.com/novel/the-regressor/chapter-12") == "The Regressor", "guess_title skips generic 'novel' and chapter segments")
ok(L.guess_title("https://www.site.com/") == "site.com", "guess_title falls back to the host")
ok(L.host_of("https://WWW.Example.com:8080/x") == "example.com", "host_of strips www and port")

# ---------------------------------------------------------------- record_run: new entry
def chap(i, base="https://site.com/novel/foo/chapter-"):
    return {"title": f"Chapter {i}", "url": f"{base}{i}", "paras": [f"Paragraph {i}.{j} " * 5 for j in range(3)]}
res1 = {"new_chapters": [chap(1), chap(2), chap(3)], "first_url": chap(1)["url"], "next_url": "https://site.com/novel/foo/chapter-4",
        "finished": False, "series_url": "https://site.com/novel/foo", "cover": (png(), "png", "image/png"),
        "synopsis": "A story about Foo.", "output": os.path.join(TMP, "books", "Foo.epub")}
params1 = dict(title="Foo", author="Bar", source_url="https://site.com/novel/foo", mode="toc", folder=os.path.join(TMP, "books"), remove=["ads"], synopsis=None, cover_replace=False)
e = lib.record_run(params1, res1)
ok(e and e["title"] == "Foo" and e["site"] == "site.com" and e["author"] == "Bar", "entry created with title, site and author")
ok(e["chapters_total"] == 3 and e["last_title"] == "Chapter 3" and e["next_url"].endswith("chapter-4") and not e["finished"], "resume point + chapter count saved")
ok(e["synopsis"] == "A story about Foo." and e["series_url"] == "https://site.com/novel/foo" and e["remove"] == ["ads"], "synopsis, website and filters saved")
ok(lib.cover_path(e) and os.path.exists(lib.cover_path(e)), "cover image stored in the library")
t = lib.thumb(e); ok(t and Image.open(t).size[0] <= 110 and Image.open(t).size[1] <= 160, "thumbnail created, fits 110x160")
t2 = lib.thumb(e, L.THUMB_LARGE); ok(t2 and max(Image.open(t2).size) <= 290, "large thumbnail for the details window")
ok(len(lib.load_chapters(e["id"])) == 3 and lib.cache_size(e["id"]) > 0, "chapter text cached (gzip)")
ok(len(e["history"]) == 1 and e["history"][0]["count"] == 3, "history recorded")

# persisted: reopen
lib2 = L.Library(ROOT); e2 = lib2.get(e["id"]); ok(e2 and e2["chapters_total"] == 3 and e2["cover"], "library survives a restart")

# ---------------------------------------------------------------- record_run: update (continue)
res2 = {"new_chapters": [chap(4), chap(5), chap(6)], "first_url": chap(4)["url"], "next_url": None, "finished": True,
        "series_url": None, "cover": None, "synopsis": "", "output": res1["output"]}
params2 = dict(record=True, title="Foo", author="Bar", source_url="https://site.com/novel/foo/chapter-4", mode="continue", folder=params1["folder"], remove=[], synopsis=None, cover_replace=False, keep_source=True)
e = lib.record_run(params2, res2)
ok(e["chapters_total"] == 6 and e["last_title"] == "Chapter 6" and e["finished"] and e["next_url"] == "", "continue: totals, last chapter and 'finished' updated")
ok(e["source_url"] == "https://site.com/novel/foo" and e["first_url"].endswith("chapter-1"), "continue keeps the original source and first chapter")
ok(e["remove"] == ["ads"] and e["series_url"] == "https://site.com/novel/foo", "filters and series url kept when a run doesn't provide them")
ok(len(e["history"]) == 2 and e["history"][0]["count"] == 3, "history grows (newest first)")
ok([c["title"] for c in lib.load_chapters(e["id"])] == [f"Chapter {i}" for i in range(1, 7)], "cache holds all 6 chapters in order")
# re-downloading a chapter replaces it, never duplicates
lib.merge_chapters(e["id"], [dict(chap(3), paras=["rewritten"])]); ch = lib.load_chapters(e["id"])
ok(len(ch) == 6 and ch[2]["paras"] == ["rewritten"], "same URL replaces the saved copy in place")
# nothing new
e = lib.record_run(params2, {"new_chapters": [], "finished": True, "first_url": None, "series_url": None})
ok(e and e.get("checked") and e["finished"], "'no new chapters' only records the check")
ok(lib.record_run(dict(params2, title="Unknown Book"), {"new_chapters": []}) is None, "nothing downloaded + unknown novel -> not added")

# ---------------------------------------------------------------- listing / searching
lib.record_run(dict(params1, title="Zeta Tale", source_url="https://other.org/zeta"), dict(res1, first_url="https://other.org/zeta/c1", series_url=None, output=os.path.join(TMP, "Zeta.epub")))
ok(len(lib.all()) == 2 and [x["title"] for x in lib.all(sort="title")] == ["Foo", "Zeta Tale"], "two novels, sorted by title")
ok([x["title"] for x in lib.all(text="other.org")] == ["Zeta Tale"] and [x["title"] for x in lib.all(text="fo")] == ["Foo"], "filter matches title and website")
ok(len(lib.search("foo")) == 1 and lib.search("nothing") == [] and lib.search(e["id"])[0]["id"] == e["id"], "search by title / id")

# ---------------------------------------------------------------- continue_kwargs
foo = lib.get(e["id"])
foo["finished"], foo["next_url"] = False, "https://site.com/novel/foo/chapter-7"
kw, p = lib.continue_kwargs(foo, count=25, delay=1.5)
ok(kw["url"].endswith("chapter-7") and "skip_first" not in kw and kw["count"] == 25 and kw["title"] == "Foo", "continue starts at the saved next link")
ok(len(kw["prior_chapters"]) == 6 and kw["output"] == res1["output"], "merge: earlier chapters + same EPUB file")
ok(kw["cover_path"] and kw["auto_meta"] is False and kw["remove"] == ["ads"] and p["keep_source"] and p["mode"] == "continue", "cover, filters and params carried over")
kw2, _ = lib.continue_kwargs(foo, merge=False)
ok("prior_chapters" not in kw2 and kw2["output"].endswith("Foo - from chapter 7.epub"), "separate EPUB option names the file by its first chapter")
foo["next_url"] = ""
kw3, _ = lib.continue_kwargs(foo); ok(kw3["url"].endswith("chapter-6") and kw3.get("skip_first") is True, "finished novel: re-read the last chapter only to look for a newer link")
lib.clear_chapters(foo["id"]); kw4, _ = lib.continue_kwargs(foo, merge=True)
ok("prior_chapters" not in kw4 and "from chapter" in kw4["output"], "no saved text -> never overwrites the old EPUB with only new chapters")
try: lib.continue_kwargs({"id": "x", "title": "T"}); ok(False, "expected error")
except ValueError: ok(True, "entry without a resume point is rejected")

# two Library objects on the same folder (window + command line) must not overwrite each other
a_lib, b_lib = L.Library(ROOT), L.Library(ROOT)
a_lib.record_run(dict(params1, title="Window Novel", source_url="https://win.org/w"), dict(res1, first_url="https://win.org/w/1", series_url=None, cover=None, output=os.path.join(TMP, "w.epub")))
b_lib.record_run(dict(params1, title="Cli Novel Two", source_url="https://cli.org/c"), dict(res1, first_url="https://cli.org/c/1", series_url=None, cover=None, output=os.path.join(TMP, "c.epub")))
fresh = L.Library(ROOT); ok({"Window Novel", "Cli Novel Two"} <= {x["title"] for x in fresh.novels}, "two Library objects on one folder keep each other's novels (no lost updates)")

# ---------------------------------------------------------------- delete + corrupt index
cp = lib.cover_path(lib.get(e["id"])); lib.merge_chapters(e["id"], [chap(1)]); os.makedirs(os.path.dirname(res1["output"]), exist_ok=True); open(res1["output"], "w").write("epub")
ok(lib.delete(e["id"]) and lib.get(e["id"]) is None and not os.path.exists(cp), "delete removes entry and cover")
ok(lib.load_chapters(e["id"]) == [] and not [f for f in os.listdir(lib.thumbs) if f.startswith(e["id"])], "delete removes saved text and thumbnails")
ok(os.path.exists(res1["output"]), "delete never touches the user's EPUB file")
open(lib.index_path, "w").write("{not json"); lib3 = L.Library(ROOT)
ok(lib3.novels == [] and os.path.exists(lib.index_path + ".bak"), "corrupt library.json is backed up, app starts with an empty library")

# ================================================================= integration with the downloader
LIB2 = L.Library(os.path.join(TMP, "lib2"))
B = "https://novel.test/foo/chapter-"
pages = {}
def mk(i, nxt):
    pages[f"{B}{i}"] = {"title": f"Chapter {i}", "paras": [f"Chapter {i} line {j}. " * 12 for j in range(4)], "next": nxt}
for i in range(1, 7): mk(i, f"{B}{i+1}" if i < 6 else None)
class Page:
    url = ""
    def goto(s, u, **k): s.url = u
    def title(s): return "ok"
    def wait_for_load_state(s, *a, **k): pass
    def wait_for_timeout(s, ms): pass
    def evaluate(s, js):
        if "phrases" in js: return False
        if "og:image" in js: return None
        if "synopsis" in js: return ""
        if "out.push" in js: return [f"{B}1", f"{B}2", f"{B}3"]
        return pages[s.url]
class Ctx:
    pages = [Page()]
    def close(s): pass
    class request:
        @staticmethod
        def get(*a, **k): raise RuntimeError("no network")
class PW:
    class chromium:
        @staticmethod
        def launch_persistent_context(*a, **k): return Ctx()
class CM:
    def __enter__(s): return PW
    def __exit__(s, *a): pass
n.sync_playwright = lambda: CM()

def epub_chapters(path):
    z = zipfile.ZipFile(path)
    for nm in z.namelist():
        if nm.endswith((".xml", ".opf", ".xhtml", ".ncx")): ET.fromstring(z.read(nm))     # well-formed
    ncx = z.read("OEBPS/toc.ncx").decode()
    return ncx.count("<navPoint"), z

OUT = os.path.join(TMP, "novels"); os.makedirs(OUT)
cover_file = os.path.join(TMP, "cover.png"); open(cover_file, "wb").write(png())
res = {}; logs = []
out = n.download(url=f"{B}1", count=3, title="Foo Novel", author="Me", output=os.path.join(OUT, "Foo_Novel.epub"), delay=0, log=logs.append, result=res, cover_path=cover_file, synopsis="Foo synopsis", auto_meta=False)
ok(out and res["next_url"] == f"{B}4" and not res["finished"] and len(res["new_chapters"]) == 3, "run 1: 3 chapters, resume point = chapter 4")
ok(res["first_url"] == f"{B}1" and res["last_url"] == f"{B}3" and res["cover"] and res["synopsis"] == "Foo synopsis", "run 1 result carries first/last url, cover, synopsis")
entry = LIB2.record_run(dict(title="Foo Novel", author="Me", source_url=f"{B}1", mode="chapter", folder=OUT, remove=[], synopsis="Foo synopsis", cover_replace=True), res)
ok(entry["next_url"] == f"{B}4" and LIB2.cover_path(entry), "library remembers run 1")

kw, params = LIB2.continue_kwargs(entry, count=2, delay=0)
res = {}; out2 = n.download(log=logs.append, result=res, **kw)
nav, z = epub_chapters(out2)
ok(out2 == out and nav == 7, f"run 2 (merge): same EPUB; contents = synopsis + table of contents + 5 chapters ({nav} entries)")
ok(len(res["new_chapters"]) == 2 and res["next_url"] == f"{B}6" and not res["finished"], "run 2: chapters 4-5 added, resume point = chapter 6")
ok(z.read("OEBPS/ch0005.xhtml") and "Chapter 5 line 0" in z.read("OEBPS/ch0005.xhtml").decode() and "OEBPS/ch0006.xhtml" not in z.namelist(), "merged EPUB holds chapters 1-5 in order")
ok(any(nm.startswith("OEBPS/cover.") for nm in z.namelist()) and "Foo synopsis" in z.read("OEBPS/synopsis.xhtml").decode(), "cover and synopsis stay in the merged book")
entry = LIB2.record_run(params, res); ok(entry["chapters_total"] == 5, "library: 5 chapters")

kw, params = LIB2.continue_kwargs(entry, count=10, delay=0)
res = {}; out3 = n.download(log=logs.append, result=res, **kw)
ok(res["finished"] and res["next_url"] is None and len(res["new_chapters"]) == 1, "run 3: last chapter downloaded, end reached")
entry = LIB2.record_run(params, res); ok(entry["finished"] and entry["chapters_total"] == 6 and epub_chapters(out3)[0] == 8, "library: finished, 6 chapters, EPUB lists 8 entries")
ok("Chapter 6 line 0" in epub_chapters(out3)[1].read("OEBPS/ch0006.xhtml").decode(), "final EPUB has all 6 chapters")

kw, params = LIB2.continue_kwargs(entry, count=10, delay=0); ok(kw.get("skip_first") and kw["url"] == f"{B}6", "finished novel: next continue re-reads chapter 6 only")
res = {}; logs.clear(); r4 = n.download(log=logs.append, result=res, **kw)
ok(r4 is None and res["finished"] and not res["new_chapters"] and any("No new chapters yet" in l for l in logs), "no new chapter -> 'No new chapters yet', nothing overwritten")
before = open(out3, "rb").read(); LIB2.record_run(params, res); ok(open(out3, "rb").read() == before and LIB2.get(entry["id"]).get("checked"), "EPUB untouched, last check recorded")

mk(6, f"{B}7"); mk(7, None)                      # the author publishes chapter 7
res = {}; out5 = n.download(log=logs.append, result=res, **kw)
ok(out5 and [c["title"] for c in res["new_chapters"]] == ["Chapter 7"] and res["finished"], "a newly published chapter is found through the old last chapter")
entry = LIB2.record_run(params, res); nav5, z5 = epub_chapters(out5)
ok(entry["chapters_total"] == 7 and "Chapter 6 line 0" in z5.read("OEBPS/ch0006.xhtml").decode() and "Chapter 7 line 0" in z5.read("OEBPS/ch0007.xhtml").decode(), "chapter 6 is not duplicated; chapter 7 appended")

# stop in the middle: the resume point is the chapter that was not finished
LIB3 = L.Library(os.path.join(TMP, "lib3")); calls = {"n": 0}
def stopper(): calls["n"] += 1; return calls["n"] > 2
res = {}; o6 = n.download(url=f"{B}1", count=6, title="Stopper", output=os.path.join(OUT, "Stopper.epub"), delay=0, log=lambda m: None, should_stop=stopper, result=res, auto_meta=False)
ok(o6 and len(res["new_chapters"]) == 2 and res["next_url"] == f"{B}3" and not res["finished"], "stopped after 2 chapters: resume point is chapter 3")
ent = LIB3.record_run(dict(title="Stopper", author="x", source_url=f"{B}1", mode="chapter", folder=OUT, remove=[], synopsis=None, cover_replace=False), res)
kw, p = LIB3.continue_kwargs(ent, count=10, delay=0); res = {}; o7 = n.download(log=lambda m: None, result=res, **kw)
ent = LIB3.record_run(p, res); ok(ent["chapters_total"] == 7 and epub_chapters(o7)[0] == 8, "continue after Stop finishes the book (table of contents + 7 chapters)")

# separate EPUB per batch
kw, p = LIB2.continue_kwargs(LIB2.get(entry["id"]), merge=False); ok(kw["output"].endswith("from chapter 8.epub"), "separate-batch file name")

# ---------------------------------------------------------------- command line
import contextlib
n_lib = os.path.join(TMP, "clilib"); L.default_root = lambda: n_lib
def cli(*args):
    buf = io.StringIO(); sys.argv = ["novel2epub"] + list(args); code = 0
    with contextlib.redirect_stdout(buf):
        try: n.main()
        except SystemExit as ex: code = ex.code if isinstance(ex.code, int) else (1 if ex.code else 0); buf.write(str(ex.code or ""))
    return code, buf.getvalue()
code, o = cli("--list-library"); ok(code == 0 and "empty" in o, "CLI: empty library message")
code, o = cli(f"{B}1", "-n", "2", "--title", "Cli Novel", "--delay", "0", "-o", os.path.join(OUT, "cli.epub")); ok(code == 0, "CLI: download records into the library")
code, o = cli("--list-library"); ok("Cli Novel" in o and "2 chapters" in o and "novel.test" in o, "CLI: --list-library shows title, website, chapters: " + o.strip().replace("\n", " | "))
code, o = cli("--continue", "cli nov", "-n", "10", "--delay", "0"); ok(code == 0, "CLI: --continue works with a partial title")
code, o = cli("--list-library"); ok("7 chapters" in o and "(finished)" in o, "CLI: continued to the end (7 chapters now): " + o.strip())
code, o = cli("--continue", "nope"); ok(code != 0 and "No novel matching" in o, "CLI: unknown title is reported")
code, o = cli(f"{B}1", "-n", "1", "--title", "Private", "--delay", "0", "--no-library", "-o", os.path.join(OUT, "p.epub"))
code, o = cli("--list-library"); ok("Private" not in o, "CLI: --no-library keeps it out of the library")
shutil.rmtree(TMP, ignore_errors=True)
print(f"\nALL LIBRARY TESTS PASSED ({ok_count} checks)")
