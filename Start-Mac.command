#!/bin/bash
# Double-click this file to start Novel to EPUB on macOS.
cd "$(dirname "$0")" || exit 1

pause() { echo; read -n 1 -s -r -p "Press any key to close..."; echo; }

# Apple's built-in /usr/bin/python3 uses an old Tk (8.5) that shows BLANK windows on current macOS.
# So we look for a Python whose Tk is 8.6 or newer (python.org installer or Homebrew).
good() { "$1" -c "import sys, tkinter; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; }

PY=""
for c in /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 \
         /usr/local/bin/python3.13 /usr/local/bin/python3.12 /usr/local/bin/python3.11 \
         /Library/Frameworks/Python.framework/Versions/Current/bin/python3 \
         /opt/homebrew/bin/python3 /usr/local/bin/python3 \
         python3.13 python3.12 python3.11 python3.10 python3; do
  p=$(command -v "$c" 2>/dev/null) || continue
  [ "$p" = "/usr/bin/python3" ] && continue
  if good "$p"; then PY="$p"; break; fi
done

if [ -z "$PY" ]; then
  echo "Could not find a suitable Python 3 (with Tk 8.6 or newer)."
  echo "Fix (pick one):"
  echo "  - install Python from https://www.python.org/downloads/  (includes a good Tk)"
  echo "  - or with Homebrew:  brew install python@3.12 python-tk@3.12"
  pause; exit 1
fi
echo "Using: $PY"

# An old virtual environment built on the wrong Python must be rebuilt
if [ -d venv ] && ! venv/bin/python -c "import sys, tkinter; sys.exit(0 if tkinter.TkVersion >= 8.6 else 1)" >/dev/null 2>&1; then
  echo "Rebuilding the virtual environment (the old one used an incompatible Tk)..."
  rm -rf venv
fi

if [ ! -d venv ]; then "$PY" -m venv venv || { echo "Could not create the environment."; pause; exit 1; }; fi
source venv/bin/activate
if [ ! -f venv/.installed ] || [ requirements.txt -nt venv/.installed ]; then
  echo "Installing requirements (first run only)..."
  pip install -q -r requirements.txt && touch venv/.installed || { echo "Install failed."; pause; exit 1; }
fi
python novel2epub_gui.py
