#!/usr/bin/env python3
"""
Library of the novels you have downloaded: cover, synopsis, website, where you stopped, history,
and the chapter text (so a continued download can be added to the same EPUB).

Everything lives in the app-data folder (outside the project):
    <app data>/NovelToEpub/library/
        library.json        the list of novels
        covers/<id>.jpg     cover images
        thumbs/<id>_*.png   small pictures shown in the window (needs Pillow)
        chapters/<id>.json.gz   saved chapter text (private, used for "add to the existing EPUB")
"""
import gzip
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from urllib.parse import urlparse

try:
    from PIL import Image
    HAVE_PIL = True
except Exception:                      # Pillow is optional: without it the window shows no thumbnails
    Image = None
    HAVE_PIL = False

INDEX_VERSION = 1
THUMB_SMALL = (110, 160)
THUMB_LARGE = (200, 290)
HISTORY_LIMIT = 30


def default_root():
    import novel2epub
    return os.path.join(novel2epub.app_data_dir(), "library")


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def host_of(url):
    h = (urlparse(url or "").hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


_GENERIC_SEGMENTS = re.compile(r"(novel|novels|book|books|series|read|reader|manga|title|\d+)", re.I)


def guess_title(url):
    """'https://site/novel/the-regressor/chapter-1' -> 'The Regressor'."""
    best = ""
    for seg in [s for s in urlparse(url or "").path.split("/") if s]:
        seg = re.sub(r"[-_]?(chapter|chap|ch)[-_]?\d+.*$", "", seg, flags=re.I)
        if seg and not _GENERIC_SEGMENTS.fullmatch(seg):
            best = seg
            break
    title = re.sub(r"[-_]+", " ", best).strip().title()
    return title or host_of(url) or "Web Novel"


def _slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:60] or "novel"


class Library:
    def __init__(self, root=None):
        self.root = root or default_root()
        self.covers = os.path.join(self.root, "covers")
        self.thumbs = os.path.join(self.root, "thumbs")
        self.cache = os.path.join(self.root, "chapters")
        for d in (self.root, self.covers, self.thumbs, self.cache):
            os.makedirs(d, exist_ok=True)
        self.index_path = os.path.join(self.root, "library.json")
        self.novels = []
        self.load()

    # ------------------------------------------------------------ index
    def load(self):
        self.novels = []
        if not os.path.exists(self.index_path):
            return
        try:
            with open(self.index_path, encoding="utf-8") as f:
                data = json.load(f)
            self.novels = [n for n in data.get("novels", []) if isinstance(n, dict) and n.get("id")]
        except (OSError, ValueError, AttributeError):
            try:                                   # keep the unreadable file, start with an empty library
                shutil.copy(self.index_path, self.index_path + ".bak")
            except OSError:
                pass
            self.novels = []

    def save(self):
        tmp = self.index_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"version": INDEX_VERSION, "novels": self.novels}, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.index_path)

    @staticmethod
    def make_id(site, title):
        return hashlib.sha1(f"{site}|{title.strip().lower()}".encode("utf-8")).hexdigest()[:12]

    def get(self, nid):
        for n in self.novels:
            if n["id"] == nid:
                return n
        return None

    def all(self, sort="updated", text=""):
        items = list(self.novels)
        t = (text or "").strip().lower()
        if t:
            items = [n for n in items if t in n.get("title", "").lower() or t in n.get("site", "").lower()
                     or t in n.get("author", "").lower()]
        if sort == "title":
            items.sort(key=lambda n: n.get("title", "").lower())
        elif sort == "site":
            items.sort(key=lambda n: (n.get("site", ""), n.get("title", "").lower()))
        elif sort == "added":
            items.sort(key=lambda n: n.get("added", ""), reverse=True)
        else:
            items.sort(key=lambda n: n.get("updated", ""), reverse=True)
        return items

    def search(self, text):
        """Entries whose id equals, or title/site contains, the text (exact title match wins)."""
        t = (text or "").strip().lower()
        if not t:
            return []
        exact = [n for n in self.novels if n["id"] == t or n.get("title", "").lower() == t]
        if exact:
            return exact
        return [n for n in self.novels if t in n.get("title", "").lower() or t in n.get("site", "").lower()]

    def delete(self, nid):
        """Removes the entry, its cover and its saved text. Never touches the EPUB files you made."""
        self.load()                                     # another window / the CLI may have changed the file
        e = self.get(nid)
        if not e:
            return False
        self.novels = [n for n in self.novels if n["id"] != nid]
        for d in (self.covers, self.thumbs):
            for f in os.listdir(d):
                if f.startswith(nid):
                    try:
                        os.remove(os.path.join(d, f))
                    except OSError:
                        pass
        self.clear_chapters(nid)
        self.save()
        return True

    # ------------------------------------------------------------ covers
    def set_cover(self, entry, data, ext):
        ext = (ext or "jpg").lower().lstrip(".")
        for f in os.listdir(self.covers):
            if f.startswith(entry["id"] + "."):
                try:
                    os.remove(os.path.join(self.covers, f))
                except OSError:
                    pass
        for f in os.listdir(self.thumbs):
            if f.startswith(entry["id"]):
                try:
                    os.remove(os.path.join(self.thumbs, f))
                except OSError:
                    pass
        name = f"{entry['id']}.{ext}"
        with open(os.path.join(self.covers, name), "wb") as fh:
            fh.write(data)
        entry["cover"] = name

    def cover_path(self, entry):
        name = entry.get("cover")
        if not name:
            return None
        p = os.path.join(self.covers, name)
        return p if os.path.exists(p) else None

    def thumb(self, entry, size=THUMB_SMALL):
        """Path of a PNG thumbnail (Tk can show PNG without extra libraries), or None."""
        if not HAVE_PIL:
            return None
        cp = self.cover_path(entry)
        if not cp:
            return None
        out = os.path.join(self.thumbs, f"{entry['id']}_{size[0]}x{size[1]}.png")
        if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(cp):
            return out
        try:
            im = Image.open(cp)
            im.load()
            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                im = im.convert("RGBA")
                bg = Image.new("RGB", im.size, (255, 255, 255))
                bg.paste(im, mask=im.split()[-1])
                im = bg
            else:
                im = im.convert("RGB")
            im.thumbnail(size, getattr(Image, "Resampling", Image).LANCZOS)
            im.save(out, "PNG")
            return out
        except Exception:
            return None

    # ------------------------------------------------------------ saved chapter text
    def _cache_path(self, nid):
        return os.path.join(self.cache, nid + ".json.gz")

    def load_chapters(self, nid):
        """[{'title','url','paras'}, ...] in reading order."""
        p = self._cache_path(nid)
        if not os.path.exists(p):
            return []
        try:
            with gzip.open(p, "rt", encoding="utf-8") as f:
                data = json.load(f)
            return [c for c in data if isinstance(c, dict) and "paras" in c]
        except (OSError, ValueError, EOFError):
            return []

    def merge_chapters(self, nid, new_chapters):
        """Adds chapters (a repeated URL replaces its older copy). Returns the total saved."""
        merged = {}
        for c in self.load_chapters(nid) + list(new_chapters):
            merged[c.get("url") or ("#" + c.get("title", ""))] = c
        chapters = list(merged.values())
        tmp = self._cache_path(nid) + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(chapters, f, ensure_ascii=False)
        os.replace(tmp, self._cache_path(nid))
        return len(chapters)

    def clear_chapters(self, nid):
        try:
            os.remove(self._cache_path(nid))
        except OSError:
            pass

    def cache_size(self, nid):
        try:
            return os.path.getsize(self._cache_path(nid))
        except OSError:
            return 0

    # ------------------------------------------------------------ remembering a download
    def record_run(self, params, result):
        """Create or update the library entry after a download.

        params: title, author, source_url, mode, folder, remove (list), synopsis, cover_replace, keep_source
        result: the dict filled in by novel2epub.download()
        Returns the entry, or None when there is nothing to remember yet.
        """
        self.load()                                     # another window / the CLI may have changed the file
        new = result.get("new_chapters") or []
        site = host_of(result.get("first_url") or params.get("source_url") or "")
        title = (params.get("title") or "").strip()
        if not title or title == "Web Novel":
            title = guess_title(result.get("series_url") or params.get("source_url") or "")
        nid = self.make_id(site, title)
        entry = self.get(nid)

        if not new:                                     # e.g. "continue" found nothing new
            if entry is not None:
                entry["checked"] = now()
                if result.get("finished"):
                    entry["finished"] = True
                self.save()
            return entry

        if entry is None:
            entry = {"id": nid, "added": now(), "history": [], "cover": "", "synopsis": "", "author": "Unknown"}
            self.novels.append(entry)
        entry["title"] = title
        entry["site"] = site
        author = (params.get("author") or "").strip()
        if author and author != "Unknown":
            entry["author"] = author
        syn = (params.get("synopsis") or result.get("synopsis") or "").strip()
        if syn and (not entry.get("synopsis") or params.get("synopsis") or not entry["synopsis"].strip()):
            entry["synopsis"] = syn
        if not params.get("keep_source") or not entry.get("source_url"):
            entry["source_url"] = params.get("source_url") or entry.get("source_url") or ""
            entry["mode"] = params.get("mode") or entry.get("mode") or ""
        if result.get("series_url"):
            entry["series_url"] = result["series_url"]
        entry.setdefault("first_url", new[0]["url"])
        entry["last_url"] = new[-1]["url"]
        entry["last_title"] = new[-1]["title"]
        entry["next_url"] = result.get("next_url") or ""
        entry["finished"] = bool(result.get("finished"))
        entry["remove"] = list(params.get("remove") or entry.get("remove") or [])
        out = result.get("output") or ""
        if out:
            entry["epub_path"] = out
            entry["folder"] = os.path.dirname(os.path.abspath(out))
        cover = result.get("cover")
        if cover and (not self.cover_path(entry) or params.get("cover_replace")):
            self.set_cover(entry, cover[0], cover[1])
        entry["chapters_total"] = self.merge_chapters(nid, new)
        entry["history"] = ([{"when": now(), "count": len(new), "first": new[0]["title"],
                              "last": new[-1]["title"], "file": os.path.basename(out)}]
                            + entry.get("history", []))[:HISTORY_LIMIT]
        entry["updated"] = now()
        entry.pop("checked", None)
        self.save()
        return entry

    # ------------------------------------------------------------ continuing
    def continue_kwargs(self, entry, count=50, delay=2.0, merge=True, folder=None):
        """Arguments for novel2epub.download() that carry on where the entry stopped,
        plus the params to give back to record_run(). Returns (kwargs, params)."""
        e = entry
        kw = dict(count=count, title=e["title"], author=e.get("author") or "Unknown", delay=delay,
                  remove=e.get("remove") or [], synopsis=e.get("synopsis") or None,
                  cover_path=self.cover_path(e), auto_meta=False)
        if e.get("next_url"):
            kw["url"] = e["next_url"]
        elif e.get("last_url"):
            kw["url"] = e["last_url"]          # the end was reached earlier: look for a newer chapter
            kw["skip_first"] = True
        else:
            raise ValueError("This novel has no resume point yet.")

        prior = self.load_chapters(e["id"]) if merge else []
        merge = merge and bool(prior)          # never overwrite the old EPUB with only the new chapters
        if merge:
            kw["prior_chapters"] = [(c.get("title", ""), c["paras"]) for c in prior]
        folder = folder or e.get("folder") or (os.path.dirname(e["epub_path"]) if e.get("epub_path") else ".")
        if merge and e.get("epub_path"):
            kw["output"] = e["epub_path"]
        else:
            nxt = int(e.get("chapters_total") or 0) + 1
            kw["output"] = os.path.join(folder, f"{_slug(e['title'])} - from chapter {nxt}.epub")
        params = dict(record=True, title=e["title"], author=e.get("author") or "Unknown",
                      source_url=e.get("source_url") or "", mode="continue", folder=folder,
                      remove=e.get("remove") or [], synopsis=None, cover_replace=False, keep_source=True)
        return kw, params


# ---------------------------------------------------------------- display helpers (used by the window and the CLI)
def status_text(entry):
    if entry.get("finished"):
        return "Finished: no newer chapter was found"
    return "In progress"


def summary_lines(entry):
    last = entry.get("last_title") or "-"
    total = entry.get("chapters_total") or 0
    who = entry.get("author") if entry.get("author") not in (None, "", "Unknown") else ""
    return [
        entry.get("title", ""),
        " \u00b7 ".join(x for x in (who, entry.get("site", "")) if x),
        f"Last chapter: {last}   \u00b7   {total} chapter{'s' if total != 1 else ''} downloaded",
        f"{status_text(entry)}   \u00b7   updated {entry.get('updated', '-')}",
    ]
