# One-time setup of the "Industry Mill 3040 (latest)" desktop icon.
#
# Copies launch-latest.ps1 to %LOCALAPPDATA%\IndustryMill3040\latest, draws a
# small icon and puts a shortcut on the desktop. After this, every click on
# the icon fetches the newest commit of the mill GUI branch and opens it.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File packaging\windows\install-latest.ps1
#   ... -Branch some/other-branch   to follow another branch (writes branch.txt)

param([string]$Branch = "")

$ErrorActionPreference = "Stop"
$Root = Join-Path $env:LOCALAPPDATA "IndustryMill3040\latest"
New-Item -ItemType Directory -Force -Path $Root | Out-Null
Copy-Item (Join-Path $PSScriptRoot "launch-latest.ps1") (Join-Path $Root "launch-latest.ps1") -Force
if ($Branch) { Set-Content -Path (Join-Path $Root "branch.txt") -Value $Branch }

# Icon: dark tile, "3040" over "MILL" (System.Drawing, no extra packages).
$ico = Join-Path $Root "industry-mill.ico"
Add-Type -AssemblyName System.Drawing
$bmp = New-Object System.Drawing.Bitmap 64, 64
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = "AntiAlias"; $g.TextRenderingHint = "AntiAliasGridFit"
$g.Clear([System.Drawing.Color]::FromArgb(255, 28, 36, 48))
$g.FillRectangle((New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 245, 158, 11))), 0, 52, 64, 12)
$fmt = New-Object System.Drawing.StringFormat; $fmt.Alignment = "Center"
$g.DrawString("3040", (New-Object System.Drawing.Font "Segoe UI", 17, ([System.Drawing.FontStyle]::Bold), ([System.Drawing.GraphicsUnit]::Pixel)),
    [System.Drawing.Brushes]::White, (New-Object System.Drawing.RectangleF 0, 6, 64, 26), $fmt)
$g.DrawString("MILL", (New-Object System.Drawing.Font "Segoe UI", 13, ([System.Drawing.FontStyle]::Bold), ([System.Drawing.GraphicsUnit]::Pixel)),
    (New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(255, 148, 163, 184))), (New-Object System.Drawing.RectangleF 0, 30, 64, 20), $fmt)
$g.Dispose()
$icon = [System.Drawing.Icon]::FromHandle($bmp.GetHicon())
$fs = [System.IO.File]::Create($ico); $icon.Save($fs); $fs.Close()

$ws = New-Object -ComObject WScript.Shell
$lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "Industry Mill 3040 (latest).lnk"
$s = $ws.CreateShortcut($lnk)
$s.TargetPath = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
$s.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File `"$(Join-Path $Root 'launch-latest.ps1')`""
$s.WorkingDirectory = $Root
$s.IconLocation = "$ico,0"
$s.Description = "Industry Mill 3040 GUI - fetches the newest build, then opens (Offline / Sim)"
$s.Save()
Write-Host "Desktop shortcut: $lnk"
Write-Host "Launcher folder:  $Root"
