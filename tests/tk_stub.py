"""A strict stand-in for tkinter, used to test the GUI code where no display/Tk is available.
It raises the errors real Tk raises for common mistakes: mixing pack and grid in one container,
unknown widget options, images Tk cannot read."""
import sys
import types


class TclError(Exception):
    pass


STD = {"class", "cursor", "name", "style", "takefocus"}
ALLOWED = {
    "Frame": STD | {"border", "borderwidth", "height", "padding", "relief", "width"},
    "Label": STD | {"anchor", "background", "border", "borderwidth", "compound", "font", "foreground", "image",
                    "justify", "padding", "relief", "state", "text", "textvariable", "underline", "width", "wraplength"},
    "Button": STD | {"command", "compound", "default", "image", "padding", "state", "text", "textvariable",
                     "underline", "width"},
    "Entry": STD | {"background", "exportselection", "font", "foreground", "invalidcommand", "justify", "show",
                    "state", "textvariable", "validate", "validatecommand", "width", "xscrollcommand"},
    "Checkbutton": STD | {"command", "compound", "image", "offvalue", "onvalue", "padding", "state", "text",
                          "textvariable", "underline", "variable", "width"},
    "Radiobutton": STD | {"command", "compound", "image", "padding", "state", "text", "textvariable", "underline",
                          "value", "variable", "width"},
    "Spinbox": STD | {"from_", "to", "increment", "textvariable", "width", "values", "wrap", "format", "command",
                      "state", "font", "foreground", "justify", "validate", "validatecommand", "invalidcommand",
                      "exportselection", "xscrollcommand", "background"},
    "Combobox": STD | {"values", "textvariable", "state", "width", "height", "postcommand", "font", "foreground",
                       "justify", "exportselection", "validate", "validatecommand", "invalidcommand", "background",
                       "xscrollcommand"},
    "Scrollbar": STD | {"command", "orient"},
    "Notebook": STD | {"height", "padding", "width"},
    "Progressbar": STD | {"length", "maximum", "mode", "orient", "phase", "value", "variable"},
    "Canvas": {"background", "bg", "highlightthickness", "yscrollcommand", "xscrollcommand", "width", "height",
               "scrollregion", "borderwidth", "relief", "highlightbackground", "highlightcolor", "cursor"},
    "Text": {"height", "width", "wrap", "state", "font", "background", "foreground", "padx", "pady", "relief",
             "borderwidth", "yscrollcommand", "xscrollcommand", "undo", "cursor", "bg", "fg"},
    "Tk": set(), "Toplevel": {"background", "padx", "pady"},
}
PACK = {"side", "fill", "expand", "padx", "pady", "anchor", "ipadx", "ipady", "before", "after", "in_"}
GRID = {"row", "column", "rowspan", "columnspan", "sticky", "padx", "pady", "ipadx", "ipady", "in_"}


class Var:
    default = ""

    def __init__(self, master=None, value=None, **k):
        self.v = self.default if value is None else value
        self.traces = []

    def get(self):
        return self.v

    def set(self, v):
        self.v = v
        for cb in self.traces:
            cb("x", "", "write")

    def trace_add(self, mode, cb):
        self.traces.append(cb)


class StringVar(Var):
    default = ""


class IntVar(Var):
    default = 0


class DoubleVar(Var):
    default = 0.0


class BooleanVar(Var):
    default = False


class Widget:
    kind = "Frame"

    def __init__(self, master=None, **kw):
        self.master = master
        self.children = []
        self.kw = {}
        self._mgr = None            # geometry manager used by the slaves of this widget
        self.bindings = {}
        self.alive = True
        self._check(kw)
        self.kw.update(kw)
        if master is not None:
            master.children.append(self)

    def _check(self, kw):
        allowed = ALLOWED.get(self.kind)
        for k in kw:
            if allowed is not None and k not in allowed:
                raise TclError(f'unknown option "-{k}" for {self.kind}')

    def configure(self, **kw):
        self._check(kw)
        self.kw.update(kw)

    config = configure

    def cget(self, k):
        return self.kw.get(k)

    def _manage(self, name, kw, allowed):
        for k in kw:
            if k not in allowed:
                raise TclError(f'bad option "-{k}" for {name}')
        m = self.master
        if m is not None:
            if m._mgr and m._mgr != name:
                raise TclError(f"cannot use geometry manager {name} inside {m.kind} which already has "
                               f"slaves managed by {m._mgr}")
            m._mgr = name

    def pack(self, **kw):
        self._manage("pack", kw, PACK)

    def grid(self, **kw):
        self._manage("grid", kw, GRID)

    def columnconfigure(self, *a, **k): pass
    rowconfigure = columnconfigure

    def bind(self, seq, fn=None, add=None):
        self.bindings[seq] = fn

    def bind_all(self, seq, fn=None, add=None):
        self.bindings[seq] = fn

    def unbind_all(self, seq):
        self.bindings.pop(seq, None)

    def destroy(self):
        for c in list(self.children):
            c.destroy()
        self.alive = False
        if self.master is not None and self in self.master.children:
            self.master.children.remove(self)
            if not self.master.children:
                self.master._mgr = None

    def winfo_children(self):
        return list(self.children)

    # window-ish things
    def title(self, t=None): self.kw["title"] = t
    def geometry(self, g=None): self.kw["geometry"] = g
    def minsize(self, *a): pass
    def transient(self, *a): pass
    def lift(self): pass
    def update_idletasks(self): pass
    def after(self, *a, **k): pass
    def mainloop(self): pass
    def winfo_screenwidth(self): return 1440
    def winfo_screenheight(self): return 800
    def withdraw(self): pass
    def focus_set(self): pass
    def grab_set(self): pass


class Tk(Widget):
    kind = "Tk"

    def __init__(self):
        super().__init__(None)


class Toplevel(Widget):
    kind = "Toplevel"


def _w(kind, extra=None):
    return type(kind, (Widget,), dict(kind=kind, **(extra or {})))


class Entry(_w("Entry")):
    pass


class Notebook(_w("Notebook")):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.tabs, self.current = [], 0

    def add(self, child, **kw):
        if child.master is not self:
            raise TclError("notebook tab must be a child of the notebook")
        self.tabs.append(child)

    def select(self, i=None):
        if i is None:
            return self.tabs[self.current]
        self.current = i

    def index(self, tab):
        return self.tabs.index(tab)


class Canvas(_w("Canvas")):
    def create_window(self, pos, window=None, anchor=None, **k):
        if window is None or window.master is not self:
            raise TclError("window must be a child of the canvas")
        return 1

    def itemconfigure(self, *a, **k): pass
    def bbox(self, *a): return (0, 0, 10, 10)
    def yview(self, *a): pass
    def yview_scroll(self, n, what): self.scrolled = (n, what)


class Text(_w("Text")):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.text = ""

    def insert(self, pos, s, *a):
        if self.kw.get("state") == "disabled":
            return
        self.text += s

    def get(self, *a): return self.text
    def see(self, *a): pass


class ScrolledText(Text):
    pass


class PhotoImage:
    def __init__(self, file=None, **k):
        try:
            head = open(file, "rb").read(8)
        except OSError as e:
            raise TclError(f"couldn't open {file}: {e}")
        if head != b"\x89PNG\r\n\x1a\n" and not head.startswith(b"GIF8"):
            raise TclError("couldn't recognize data in image file (Tk reads PNG/GIF only)")
        self.file = file


class Style:
    def lookup(self, *a): return "#ececec"


def install():
    tk = types.ModuleType("tkinter")
    ttk = types.ModuleType("tkinter.ttk")
    for n, c in (("Tk", Tk), ("Toplevel", Toplevel), ("Canvas", Canvas), ("Text", Text), ("PhotoImage", PhotoImage),
                 ("StringVar", StringVar), ("IntVar", IntVar), ("DoubleVar", DoubleVar), ("BooleanVar", BooleanVar)):
        setattr(tk, n, c)
    tk.TkVersion = 8.6
    for n in ("Frame", "Label", "Button", "Checkbutton", "Radiobutton", "Spinbox", "Combobox", "Scrollbar", "Progressbar"):
        setattr(ttk, n, _w(n))
    ttk.Scrollbar = type("Scrollbar", (_w("Scrollbar"),), {"set": lambda self, *a: None})
    ttk.Entry, ttk.Notebook, ttk.Style = Entry, Notebook, Style
    st = types.ModuleType("tkinter.scrolledtext")
    st.ScrolledText = ScrolledText
    fd = types.ModuleType("tkinter.filedialog")
    fd.askdirectory = lambda **k: ""
    fd.askopenfilename = lambda **k: ""
    mb = types.ModuleType("tkinter.messagebox")
    mb.calls = []
    mb.answer = True
    for n in ("showinfo", "showerror", "askyesno"):
        def make(name):
            def f(title, msg, **k):
                mb.calls.append((name, title, msg))
                return mb.answer if name == "askyesno" else None
            return f
        setattr(mb, n, make(n))
    tk.ttk, tk.filedialog, tk.messagebox, tk.scrolledtext = ttk, fd, mb, st
    for name, mod in (("tkinter", tk), ("tkinter.ttk", ttk), ("tkinter.filedialog", fd),
                      ("tkinter.messagebox", mb), ("tkinter.scrolledtext", st)):
        sys.modules[name] = mod
    return tk, mb


def walk(w):
    yield w
    for c in w.children:
        yield from walk(c)


def find(root, kind=None, text=None):
    return [w for w in walk(root) if (kind is None or w.kind == kind) and (text is None or w.kw.get("text") == text)]
