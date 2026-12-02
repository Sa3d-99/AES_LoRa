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
powershell.exe -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $p=Join-Path ([Environment]::GetFolderPath('Desktop')) 'AirLink.lnk'; $s=$w.CreateShortcut($p); if (!(Test-Path -LiteralPath $p) -or $s.TargetPath -eq (Join-Path $pwd 'AirLink.bat')) { $s.TargetPath=Join-Path $pwd 'AirLink.bat'; $s.WorkingDirectory=$pwd.Path; $s.IconLocation=(Join-Path $pwd '.venv\Scripts\pythonw.exe')+',0'; $s.Save() }"
start "" ".venv\Scripts\pythonw.exe" "%CD%\desktop\app.py"
exit /b 0
:fail
echo Setup failed. Install Python 3.10 or newer and try again.
pause
exit /b 1
