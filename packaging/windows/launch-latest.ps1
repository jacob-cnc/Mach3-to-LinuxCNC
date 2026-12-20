# Industry Mill 3040 GUI, latest build (Jacob's Windows PC, Offline / Sim preview).
#
# Each start: fetch the newest commit of the mill GUI branch from GitHub,
# refresh a private Python environment when the pinned requirements change,
# then open the GUI from that source with the mode picker (Offline or
# LinuxCNC Sim; Live is never offered on Windows). Offline or on a GitHub
# error it opens the copy it already has. Nothing here touches the working
# copy in OneDrive, the lathe programs or Conversational Mill.
#
#   Folder:  %LOCALAPPDATA%\IndustryMill3040\latest   (src, venv, update.log)
#   Branch:  branch.txt in that folder (one line), else the -Branch argument
#
# Install: packaging\windows\install-latest.ps1 (copies this script there and
# makes the desktop shortcut). Extra arguments go to the GUI, e.g. --mode offline.

param(
    [string]$Branch = "claude/mill-gui-foundation",
    [string]$Repo = "https://github.com/jacob-cnc/Mach3-to-LinuxCNC.git",
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$GuiArgs
)

$ErrorActionPreference = "Stop"
$Root = Join-Path $env:LOCALAPPDATA "IndustryMill3040\latest"
$Src = Join-Path $Root "src"
$Venv = Join-Path $Root "venv"
$Log = Join-Path $Root "update.log"
New-Item -ItemType Directory -Force -Path $Root | Out-Null
$BranchFile = Join-Path $Root "branch.txt"
if (Test-Path $BranchFile) {
    $b = (Get-Content $BranchFile -TotalCount 1).Trim()
    if ($b) { $Branch = $b }
}

function Say($text) {
    $line = "$(Get-Date -Format s)  $text"
    Write-Host $text
    Add-Content -Path $Log -Value $line
}

function Fail($text) {
    Say "ERROR: $text"
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show("$text`n`nDetails: $Log", "Industry Mill 3040 (latest)") | Out-Null
    exit 1
}

$host.UI.RawUI.WindowTitle = "Industry Mill 3040 - checking for updates"
Say "Branch $Branch"

$git = Get-Command git -ErrorAction SilentlyContinue
if (-not $git) { Fail "Git for Windows is needed to fetch the latest build (https://git-scm.com)." }

# 1. Source: a private shallow clone of one branch, reset to the newest commit.
if (-not (Test-Path (Join-Path $Src ".git"))) {
    Say "First start: downloading the source..."
    & git clone --quiet --depth 20 --branch $Branch --single-branch $Repo $Src 2>&1 | ForEach-Object { Say $_ }
    if ($LASTEXITCODE -ne 0) { Fail "Could not download the source from GitHub (offline?)." }
} else {
    $before = (& git -C $Src rev-parse HEAD).Trim()
    & git -C $Src fetch --quiet --depth 20 origin $Branch 2>&1 | ForEach-Object { Say $_ }
    if ($LASTEXITCODE -eq 0) {
        & git -C $Src checkout --quiet --force -B latest FETCH_HEAD 2>&1 | ForEach-Object { Say $_ }
        & git -C $Src clean --quiet -fdx 2>&1 | Out-Null
        $after = (& git -C $Src rev-parse HEAD).Trim()
        if ($before -ne $after) { Say "Updated $($before.Substring(0,7)) -> $($after.Substring(0,7))" }
        else { Say "Up to date ($($after.Substring(0,7)))" }
    } else {
        Say "Could not reach GitHub; opening the copy already here."
    }
}

# The launcher keeps itself current too (used from the next start on).
$fresh = Join-Path $Src "packaging\windows\launch-latest.ps1"
$self = $MyInvocation.MyCommand.Path
if ((Test-Path $fresh) -and $self -and ((Get-FileHash $fresh).Hash -ne (Get-FileHash $self).Hash)) {
    Copy-Item $fresh $self -Force
    Say "Launcher updated for the next start."
}

# 2. Python environment (3.13 as on the mill PC; any 3.11+ works for the preview).
$py = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
    Say "Creating the Python environment..."
    $tries = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $tries += ,@("py", "-3.13"); $tries += ,@("py", "-3") }
    $tries += ,@("python")
    # py.exe writes "No suitable Python runtime found" to stderr when 3.13 is
    # missing; Windows PowerShell 5.1 would turn that into a stop under "Stop".
    $ErrorActionPreference = "Continue"
    foreach ($t in $tries) {
        if (Test-Path $py) { break }
        $exe = $t[0]; $rest = @($t | Select-Object -Skip 1)
        & $exe @rest -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        & $exe @rest -m venv $Venv 2>&1 | ForEach-Object { Say $_ }
    }
    $ErrorActionPreference = "Stop"
    if (-not (Test-Path $py)) { Fail "Python 3.11 or newer is needed (3.13 recommended, https://www.python.org/downloads/)." }
}
$req = Join-Path $Src "packaging\requirements-windows.txt"
$want = (Get-FileHash $req -Algorithm SHA256).Hash
$stamp = Join-Path $Venv "requirements.sha256"
$have = if (Test-Path $stamp) { (Get-Content $stamp -TotalCount 1).Trim() } else { "" }
if ($want -ne $have) {
    Say "Installing the GUI's Python packages (first start or new versions)..."
    # PyInstaller is only for the frozen bundle; skip it.
    $pins = Get-Content $req | Where-Object { $_ -match '^\s*[A-Za-z]' -and $_ -notmatch '^\s*pyinstaller' }
    $ErrorActionPreference = "Continue"   # pip warnings on stderr are not failures
    foreach ($attempt in 1, 2) {
        & $py -m pip install --quiet --disable-pip-version-check @pins 2>&1 | ForEach-Object { Say $_ }
        if ($LASTEXITCODE -eq 0) { break }
        if ($attempt -eq 1) { Say "pip failed; retrying in 5 s..."; Start-Sleep -Seconds 5 }
    }
    $ErrorActionPreference = "Stop"
    if ($LASTEXITCODE -ne 0) { Fail "Installing the Python packages failed." }
    Set-Content -Path $stamp -Value $want
}

$rev = (& git -C $Src log -1 --format="%h %cs").Trim()
Say "Opening Industry Mill 3040 GUI $rev"

# 3. Open the GUI without a console window. No arguments -> mode picker,
#    exactly as the frozen bundle does (desktop=True refuses Live).
#    -E -s keep any global PYTHONPATH or user site packages out.
$pyw = Join-Path $Venv "Scripts\pythonw.exe"
$code = "import sys; from gui.app import main; a = sys.argv[1:] or ['--choose-mode']; sys.exit(main(a, desktop=True))"
$appArgs = @("-E", "-s", "-c", "`"$code`"") + @($GuiArgs | Where-Object { $_ })
Start-Process -FilePath $pyw -ArgumentList $appArgs -WorkingDirectory $Src
