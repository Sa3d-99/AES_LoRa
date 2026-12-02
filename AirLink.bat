@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
  if errorlevel 1 goto fail
)
if not exist ".venv\.airlink-ready" (
  ".venv\Scripts\python.exe" -m pip install --no-cache-dir -r requirements.txt
  if errorlevel 1 goto fail
  type nul > ".venv\.airlink-ready"
)
start "" ".venv\Scripts\pythonw.exe" "%CD%\desktop\app.py"
exit /b 0
:fail
echo Setup failed. Install Python 3.10 or newer and try again.
pause
exit /b 1
