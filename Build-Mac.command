#!/bin/bash
# Double-click to build WebNovelToEpub.app on a Mac. The result is in the "release" folder.
cd "$(dirname "$0")" || exit 1
pause() { echo; read -n 1 -s -r -p "Press any key to close..."; echo; }

# Apple's built-in /usr/bin/python3 has an old Tk (8.5) that makes blank windows: find a proper Python.
good() { "$1" -c "import sys, tkinter; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; }
PY=""
for c in /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 \
         /usr/local/bin/python3.13 /usr/local/bin/python3.12 /usr/local/bin/python3.11 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3 python3.13 python3.12 python3.11 python3.10 python3; do
  p=$(command -v "$c" 2>/dev/null) || continue
  [ "$p" = "/usr/bin/python3" ] && continue
  if good "$p"; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  echo "Could not find a suitable Python 3 (with Tk 8.6 or newer)."
  echo "Install Python from https://www.python.org/downloads/  or:  brew install python@3.12 python-tk@3.12"
  pause; exit 1
fi
echo "Using: $PY"

if [ -d venv ] && ! venv/bin/python -c "import sys, tkinter; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; then
  echo "Rebuilding the virtual environment (the old one used an incompatible Tk)..."; rm -rf venv
fi
[ -d venv ] || "$PY" -m venv venv || { echo "Could not create the environment."; pause; exit 1; }
source venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt -r requirements-build.txt || { echo "Install failed."; pause; exit 1; }

python build_app.py --smoke || { echo; echo "The build failed (see above)."; pause; exit 1; }
open release
pause
