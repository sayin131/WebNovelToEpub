#!/usr/bin/env python3
"""
Builds a double-click app with PyInstaller.

    Windows -> release/WebNovelToEpub-Windows.zip              (one file: WebNovelToEpub.exe)
    macOS   -> release/WebNovelToEpub-macOS-<AppleSilicon|Intel>.zip   (WebNovelToEpub.app)
    Linux   -> release/WebNovelToEpub-Linux.zip                (one executable file)

An app can only be built on the system it is for (build the .exe on Windows, the .app on a Mac).

Quick start (needs Python 3.10+ with Tkinter and Google Chrome is only needed to *run* the app):
    pip install -r requirements.txt -r requirements-build.txt
    python build_app.py

Options:  --version v1.2.0   --smoke (start the built app's self-test)   --onedir   --no-icon
          --dry-run (only print the PyInstaller command)   --skip-checks
"""
import argparse
import importlib.util
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "WebNovelToEpub"
DISPLAY_NAME = "WebNovel to EPUB"
ENTRY = "novel2epub_gui.py"
BUNDLE_ID = "io.github.sayin131.webnoveltoepub"


# ---------------------------------------------------------------- helpers
def current_system():
    return {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")


def arch_label(machine=None):
    m = (machine or platform.machine()).lower()
    return "AppleSilicon" if m in ("arm64", "aarch64") else "Intel"


def zip_name(system, machine=None):
    if system == "macos":
        return f"{APP_NAME}-macOS-{arch_label(machine)}.zip"
    return f"{APP_NAME}-{'Windows' if system == 'windows' else 'Linux'}.zip"


def app_path(system, dist, onedir=False):
    """The thing to ship: the .app, the .exe / binary, or (onedir) the folder."""
    if system == "macos":
        return os.path.join(dist, APP_NAME + ".app")
    if onedir:
        return os.path.join(dist, APP_NAME)
    return os.path.join(dist, APP_NAME + (".exe" if system == "windows" else ""))


def executable_path(system, dist, onedir=False):
    """The program inside what we ship (used by the smoke test)."""
    if system == "macos":
        return os.path.join(dist, APP_NAME + ".app", "Contents", "MacOS", APP_NAME)
    if onedir:
        return os.path.join(dist, APP_NAME, APP_NAME + (".exe" if system == "windows" else ""))
    return app_path(system, dist)


def pyinstaller_command(system, icon=None, onedir=False, python=None, dist=None, work=None, spec=None):
    dist = dist or os.path.join(HERE, "dist")
    work = work or os.path.join(HERE, "build", "pyinstaller")
    spec = spec or os.path.join(HERE, "build")
    cmd = [python or sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
           "--name", APP_NAME, "--distpath", dist, "--workpath", work, "--specpath", spec,
           "--collect-all", "playwright",                        # Playwright's driver (Node) must travel with the app
           "--hidden-import", "PIL.Image", "--hidden-import", "library", "--hidden-import", "novel2epub"]
    if system in ("windows", "linux") and not onedir:
        cmd.append("--onefile")                                   # one file is easier to hand out
    if system == "macos":
        cmd += ["--osx-bundle-identifier", BUNDLE_ID]             # a .app is a folder already (no --onefile)
    if icon and system in ("windows", "macos"):
        cmd += ["--icon", icon]
    cmd.append(os.path.join(HERE, ENTRY))
    return cmd


def check_environment(system):
    """Returns a list of (level, message); level 'error' stops the build."""
    problems = []
    if sys.version_info < (3, 9):
        problems.append(("error", "Python 3.9 or newer is required."))
    for mod, pip, level in (("PyInstaller", "pyinstaller", "error"), ("playwright", "playwright", "error"),
                            ("PIL", "pillow", "warn")):
        if importlib.util.find_spec(mod) is None:
            msg = f"The '{pip}' package is missing: pip install -r requirements.txt -r requirements-build.txt"
            problems.append((level, msg if level == "error" else msg + " (needed for the icon and cover thumbnails)"))
    try:
        import tkinter
        if system == "macos" and tkinter.TkVersion < 8.6:
            problems.append(("error", f"This Python has Tk {tkinter.TkVersion}, which draws blank windows on macOS. "
                                      "Use Python from python.org or: brew install python@3.12 python-tk@3.12"))
    except Exception as e:
        problems.append(("error", f"Tkinter is not available ({e}). Install it first "
                                  "(Linux: sudo apt install python3-tk; macOS Homebrew: brew install python-tk@3.12)."))
    if not os.path.exists(os.path.join(HERE, ENTRY)):
        problems.append(("error", f"{ENTRY} not found next to build_app.py."))
    return problems


def clean_version(v):
    m = re.search(r"\d+(\.\d+){0,2}", v or "")
    return m.group(0) if m else "1.0.0"


def patch_info_plist(app_dir, version):
    """Friendly name, version number and 'retina' flag in the .app's Info.plist."""
    path = os.path.join(app_dir, "Contents", "Info.plist")
    with open(path, "rb") as f:
        info = plistlib.load(f)
    v = clean_version(version)
    info.update({"CFBundleDisplayName": DISPLAY_NAME, "CFBundleName": DISPLAY_NAME,
                 "CFBundleShortVersionString": v, "CFBundleVersion": v,
                 "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.utilities"})
    with open(path, "wb") as f:
        plistlib.dump(info, f, fmt=plistlib.FMT_XML)
    return info


def adhoc_sign(app_dir):
    """Editing Info.plist breaks the signature; sign again 'ad hoc' (no Apple account needed)."""
    if not shutil.which("codesign"):
        return False
    r = subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app_dir], capture_output=True, text=True)
    return r.returncode == 0


def package(system, dist, out_dir, onedir=False, machine=None):
    """Zips what was built into out_dir and returns the zip's path."""
    os.makedirs(out_dir, exist_ok=True)
    target = app_path(system, dist, onedir)
    if not os.path.exists(target):
        raise FileNotFoundError(f"Nothing to package: {target} does not exist")
    zpath = os.path.join(out_dir, zip_name(system, machine))
    if os.path.exists(zpath):
        os.remove(zpath)
    if system == "macos" and shutil.which("ditto"):
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", target, zpath], check=True)
        return zpath
    base = os.path.dirname(target)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        if os.path.isdir(target):
            for d, _dirs, files in os.walk(target):
                for fn in sorted(files):
                    p = os.path.join(d, fn)
                    z.write(p, os.path.relpath(p, base))
        else:
            zi = zipfile.ZipInfo.from_file(target, os.path.basename(target))
            zi.external_attr = 0o755 << 16                       # keep the 'executable' bit on Linux
            zi.compress_type = zipfile.ZIP_DEFLATED
            with open(target, "rb") as f:
                z.writestr(zi, f.read())
    return zpath


def smoke_test(system, dist, onedir=False, timeout=180):
    """Starts the built app with --selftest (no window) and checks that it reports SELFTEST OK."""
    exe = executable_path(system, dist, onedir)
    if not os.path.exists(exe):
        return False, f"built program not found: {exe}"
    out = os.path.join(tempfile.mkdtemp(), "selftest.txt")
    try:
        r = subprocess.run([exe, "--selftest", "--selftest-file", out], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "the self-test did not finish in time"
    text = open(out, encoding="utf-8").read() if os.path.exists(out) else (r.stdout or "")
    return (r.returncode == 0 and "SELFTEST OK" in text), text


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the WebNovel to EPUB app with PyInstaller")
    ap.add_argument("--version", default="dev", help="shown in the macOS app info, e.g. v1.2.0")
    ap.add_argument("--system", choices=("windows", "macos", "linux"), help="(for --dry-run) pretend to build for another system")
    ap.add_argument("--onedir", action="store_true", help="Windows/Linux: a folder instead of a single file (starts faster)")
    ap.add_argument("--no-icon", action="store_true")
    ap.add_argument("--smoke", action="store_true", help="run the built app's self-test")
    ap.add_argument("--dry-run", action="store_true", help="only print the PyInstaller command")
    ap.add_argument("--skip-checks", action="store_true")
    a = ap.parse_args(argv)

    system = a.system or current_system()
    if a.system and a.system != current_system() and not a.dry_run:
        sys.exit(f"An app for {a.system} can only be built on {a.system}. (Use --dry-run to just see the command.)")
    dist, out_dir = os.path.join(HERE, "dist"), os.path.join(HERE, "release")

    icon = None
    if not a.no_icon and system in ("windows", "macos"):
        try:
            import make_icon
            icons = make_icon.generate(os.path.join(HERE, "build", "icons"))
            icon = icons["ico"] if system == "windows" else icons["icns"]
        except Exception as e:
            print(f"(no icon: {e})")
    cmd = pyinstaller_command(system, icon, a.onedir, dist=dist)

    if a.dry_run:
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        return 0

    if not a.skip_checks:
        problems = check_environment(system)
        for level, msg in problems:
            print(f"{'ERROR' if level == 'error' else 'warning'}: {msg}")
        if any(level == "error" for level, _ in problems):
            return 1

    print(f"Building {APP_NAME} for {system} ...")
    shutil.rmtree(dist, ignore_errors=True)
    subprocess.run(cmd, check=True, cwd=HERE)

    if system == "macos":
        target = app_path(system, dist)
        patch_info_plist(target, a.version)
        print("Signed (ad hoc)." if adhoc_sign(target) else "(could not sign; the app still runs on this Mac)")

    if a.smoke:
        ok, text = smoke_test(system, dist, a.onedir)
        print(text)
        if not ok:
            print("SMOKE TEST FAILED: the built app is incomplete.")
            return 1

    z = package(system, dist, out_dir, a.onedir)
    print(f"\nDone: {z}  ({os.path.getsize(z) / 1048576:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
