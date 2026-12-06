@echo off
rem Double-click to build WebNovelToEpub.exe on Windows. The result is in the "release" folder.
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 (
  echo Python 3 with Tkinter was not found. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during setup.
  pause
  exit /b 1
)

if not exist venv\Scripts\python.exe %PY% -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-build.txt
if errorlevel 1 (
  echo Install failed.
  pause
  exit /b 1
)

venv\Scripts\python.exe build_app.py --smoke
if errorlevel 1 (
  echo.
  echo The build failed ^(see above^).
  pause
  exit /b 1
)
start "" release
pause
