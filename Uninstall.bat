@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; Write-Host 'Close all AirLink windows before continuing.'; if ((Read-Host 'Remove AirLink dependencies and generated files? Type YES') -cne 'YES') { exit 0 }; $paths=@('.venv','build','dist','__pycache__','desktop/__pycache__','tests/__pycache__','.pytest_cache','AirLink.spec'); if ((Read-Host 'Also delete the default received folder and its files? Type YES') -ceq 'YES') { $paths += 'received' }; $failed=$false; foreach ($p in $paths) { if (Test-Path -LiteralPath $p) { try { Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction Stop; Write-Host ('Removed: '+$p) } catch { $failed=$true; Write-Warning ('Could not remove '+$p+': '+$_.Exception.Message) } } }; if ($failed) { exit 1 }; Write-Host 'Cleanup complete. Source code and external folders were preserved.'"
if errorlevel 1 echo Some files could not be removed. Close AirLink and retry.
pause
