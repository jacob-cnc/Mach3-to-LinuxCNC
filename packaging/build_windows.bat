@echo off
:: Build the Industry Mill 3040 desktop app on the Windows dev PC.
:: Uses its OWN virtual environment (.venv-build) with Python 3.11 and the
:: lathe-matched pins. Nothing is installed into the global Python the lathe
:: project (Industry CAM Engine) uses.
setlocal
cd /d "%~dp0.."

where py >nul 2>nul || (echo Python launcher "py" not found. Install Python 3.11 from python.org. & pause & exit /b 1)
py -3.11 -c "import sys" >nul 2>nul || (echo Python 3.11 not found. Install Python 3.11 ^(same as the lathe^). & pause & exit /b 1)

if not exist .venv-build\Scripts\python.exe py -3.11 -m venv .venv-build || exit /b 1
.venv-build\Scripts\python -m pip install --upgrade pip >nul
.venv-build\Scripts\python -m pip install -r packaging\requirements-windows.txt || (pause & exit /b 1)
.venv-build\Scripts\python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller packaging\industry_mill.spec || (pause & exit /b 1)

set APP=%CD%\dist\Industry Mill 3040\Industry Mill 3040.exe
powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$d = [Environment]::GetFolderPath('Desktop');" ^
  "foreach ($m in @(@('Industry Mill 3040','',''), @('Industry Mill 3040 (Offline)','--mode offline','offline'), @('Industry Mill 3040 (Sim)','--mode sim','sim'))) {" ^
  "  $s = $ws.CreateShortcut((Join-Path $d ($m[0] + '.lnk')));" ^
  "  $s.TargetPath = '%APP%'; $s.Arguments = $m[1];" ^
  "  $s.WorkingDirectory = Split-Path '%APP%'; $s.Description = 'Industry Mill 3040 GUI ' + $m[2]; $s.Save() }"

echo.
echo Built: %APP%
echo Desktop shortcuts: Industry Mill 3040 (asks for mode), (Offline), (Sim)
pause
