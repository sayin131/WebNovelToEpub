"""Tests for the build tooling (everything except running PyInstaller itself). Works on Windows, macOS and Linux."""
import contextlib, importlib.util, io, os, plistlib, shutil, stat, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
import build_app as B
import make_icon

n_ok = 0
def ok(c, msg):
    global n_ok
    print(("PASS " if c else "FAIL ") + msg)
    if not c: sys.exit(1)
    n_ok += 1

TMP = tempfile.mkdtemp()

# ---------------------------------------------------------------- the PyInstaller command
win = B.pyinstaller_command("windows", icon="x.ico")
mac = B.pyinstaller_command("macos", icon="x.icns")
lin = B.pyinstaller_command("linux", icon="x.ico")
for name, cmd in (("windows", win), ("macos", mac), ("linux", lin)):
    ok(all(x in cmd for x in ("--noconfirm", "--clean", "--windowed")) and cmd[cmd.index("--name") + 1] == "WebNovelToEpub", f"{name}: windowed app named WebNovelToEpub")
    ok(cmd[cmd.index("--collect-all") + 1] == "playwright", f"{name}: Playwright's driver is collected into the app")
    ok("library" in cmd and "novel2epub" in cmd and "PIL.Image" in cmd, f"{name}: hidden imports (library, novel2epub, PIL.Image)")
    ok(os.path.isabs(cmd[-1]) and cmd[-1].endswith("novel2epub_gui.py"), f"{name}: entry script given as an absolute path")
ok("--onefile" in win and "--icon" in win and win[win.index("--icon") + 1] == "x.ico", "windows: one .exe with the .ico icon")
ok("--onefile" not in mac and "--osx-bundle-identifier" in mac and mac[mac.index("--icon") + 1] == "x.icns", "macos: .app (no --onefile) with bundle id and .icns icon")
ok("--onefile" in lin and "--icon" not in lin, "linux: single binary, no icon option")
ok("--onefile" not in B.pyinstaller_command("windows", onedir=True), "--onedir gives a folder build on Windows")

# ---------------------------------------------------------------- names
ok(B.zip_name("windows") == "WebNovelToEpub-Windows.zip" and B.zip_name("linux") == "WebNovelToEpub-Linux.zip", "zip names for Windows and Linux")
ok(B.zip_name("macos", "arm64") == "WebNovelToEpub-macOS-AppleSilicon.zip" and B.zip_name("macos", "x86_64") == "WebNovelToEpub-macOS-Intel.zip", "macOS zip name says Apple Silicon / Intel")
ok(B.clean_version("v1.2.3") == "1.2.3" and B.clean_version("dev") == "1.0.0" and B.clean_version("refs/tags/v2.0") == "2.0", "version numbers cleaned for the macOS app info")
ok(B.executable_path("macos", "d").replace("\\", "/").endswith("WebNovelToEpub.app/Contents/MacOS/WebNovelToEpub"), "macOS program path inside the .app")

# ---------------------------------------------------------------- icons
from PIL import Image
icons = make_icon.generate(os.path.join(TMP, "icons"))
png = Image.open(icons["png"]); ok(png.size == (1024, 1024) and png.mode == "RGBA", "icon.png 1024x1024 with transparency")
ico = Image.open(icons["ico"]); ok(ico.format == "ICO" and 256 in {s[0] for s in ico.info.get("sizes", {(256, 256)})}, "icon.ico is a real Windows icon with a 256 px image")
icns = Image.open(icons["icns"]); ok(icns.format == "ICNS" and os.path.getsize(icons["icns"]) > 10000, "icon.icns is a real macOS icon")
centre = png.getpixel((512, 512)); corner = png.getpixel((2, 2))
ok(corner[3] == 0 and centre[3] == 255, "rounded-square icon: transparent corners, solid centre")

# ---------------------------------------------------------------- macOS Info.plist
app = os.path.join(TMP, "dist_mac", "WebNovelToEpub.app"); os.makedirs(os.path.join(app, "Contents", "MacOS"))
with open(os.path.join(app, "Contents", "Info.plist"), "wb") as f:
    plistlib.dump({"CFBundleExecutable": "WebNovelToEpub", "CFBundleIdentifier": B.BUNDLE_ID, "CFBundleName": "WebNovelToEpub"}, f)
info = B.patch_info_plist(app, "v3.4.5")
again = plistlib.load(open(os.path.join(app, "Contents", "Info.plist"), "rb"))
ok(again["CFBundleShortVersionString"] == "3.4.5" and again["CFBundleDisplayName"] == "WebNovel to EPUB" and again["NSHighResolutionCapable"] is True, "Info.plist: friendly name, version, retina flag")
ok(again["CFBundleExecutable"] == "WebNovelToEpub" and again["CFBundleIdentifier"] == B.BUNDLE_ID, "Info.plist: PyInstaller's own keys are kept")

# ---------------------------------------------------------------- packaging
out = os.path.join(TMP, "release")
d_win = os.path.join(TMP, "dist_win"); os.makedirs(d_win); open(os.path.join(d_win, "WebNovelToEpub.exe"), "wb").write(b"MZ" + b"x" * 100)
z = B.package("windows", d_win, out); names = zipfile.ZipFile(z).namelist()
ok(os.path.basename(z) == "WebNovelToEpub-Windows.zip" and names == ["WebNovelToEpub.exe"], "windows: zip holds the single .exe")
d_lin = os.path.join(TMP, "dist_lin"); os.makedirs(d_lin); p = os.path.join(d_lin, "WebNovelToEpub"); open(p, "wb").write(b"\x7fELF" + b"x" * 100); os.chmod(p, 0o755)
z = B.package("linux", d_lin, out); zi = zipfile.ZipFile(z).getinfo("WebNovelToEpub")
ok((zi.external_attr >> 16) & 0o111, "linux: the zipped binary keeps its 'executable' permission")
if B.shutil.which("ditto"):
    open(os.path.join(app, "Contents", "MacOS", "WebNovelToEpub"), "wb").write(b"bin")
z = B.package("macos", os.path.join(TMP, "dist_mac"), out, machine="arm64")
names = zipfile.ZipFile(z).namelist()
ok(os.path.basename(z) == "WebNovelToEpub-macOS-AppleSilicon.zip" and any(n.replace("\\", "/").endswith("WebNovelToEpub.app/Contents/Info.plist") for n in names), "macos: zip holds WebNovelToEpub.app")
d_dir = os.path.join(TMP, "dist_onedir", "WebNovelToEpub"); os.makedirs(os.path.join(d_dir, "lib")); open(os.path.join(d_dir, "WebNovelToEpub.exe"), "wb").write(b"MZ"); open(os.path.join(d_dir, "lib", "a.dll"), "wb").write(b"d")
z = B.package("windows", os.path.join(TMP, "dist_onedir"), out, onedir=True); names = [n.replace("\\", "/") for n in zipfile.ZipFile(z).namelist()]
ok("WebNovelToEpub/WebNovelToEpub.exe" in names and "WebNovelToEpub/lib/a.dll" in names, "onedir: the whole folder is zipped")
try: B.package("windows", os.path.join(TMP, "nothing"), out); ok(False, "expected an error")
except FileNotFoundError: ok(True, "packaging nothing gives a clear error")

# ---------------------------------------------------------------- environment checks
real_find = importlib.util.find_spec
importlib.util.find_spec = lambda name, *a: None if name in ("PyInstaller", "playwright") else real_find(name, *a)
problems = B.check_environment(B.current_system())
importlib.util.find_spec = real_find
msgs = " ".join(m for _, m in problems)
ok(sum(1 for lvl, _ in problems if lvl == "error") >= 2 and "pyinstaller" in msgs and "playwright" in msgs, "missing PyInstaller / Playwright are reported with the pip command")

# ---------------------------------------------------------------- command line
def run(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "build_app.py"), *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr
code, o = run("--dry-run", "--system", "windows"); ok(code == 0 and "--onefile" in o and ".ico" in o and "PyInstaller" in o, "dry-run (windows) prints the command with --onefile and the .ico")
code, o = run("--dry-run", "--system", "macos"); ok(code == 0 and "--osx-bundle-identifier" in o and ".icns" in o and "--onefile" not in o, "dry-run (macos) prints the .app command")
other = "windows" if B.current_system() != "windows" else "macos"
code, o = run("--system", other); ok(code != 0 and "can only be built on" in o, f"building for {other} on this system is refused with an explanation")

# ---------------------------------------------------------------- smoke test runner (POSIX: uses small stand-in programs)
if os.name == "posix":
    def fake_app(body):
        d = tempfile.mkdtemp(); exe = os.path.join(d, "WebNovelToEpub")
        open(exe, "w").write("#!/bin/sh\n" + body + "\n"); os.chmod(exe, 0o755); return d
    good = fake_app('[ "$1" = "--selftest" ] || exit 9\nprintf "OK    x\\nSELFTEST OK\\n" > "$3"\nexit 0')
    res, text = B.smoke_test("linux", good); ok(res and "SELFTEST OK" in text, "smoke test: a healthy app passes")
    bad = fake_app('printf "FAIL  playwright: driver missing\\nSELFTEST FAILED\\n" > "$3"\nexit 1')
    res, text = B.smoke_test("linux", bad); ok(not res and "driver missing" in text, "smoke test: a broken app fails and shows why")
    res, text = B.smoke_test("linux", tempfile.mkdtemp()); ok(not res and "not found" in text, "smoke test: a missing program is reported")
else:
    print("SKIP smoke-test runner checks (POSIX only)")

shutil.rmtree(TMP, ignore_errors=True)
print(f"\nBUILD TOOLING TESTS PASSED ({n_ok} checks)")
