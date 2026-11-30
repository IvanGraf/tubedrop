$ErrorActionPreference = 'Stop'
$App = Join-Path $env:LOCALAPPDATA 'TubeDropLocal'
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Install-Package([string]$Id) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "Install $Id manually, or install Microsoft App Installer (winget) and rerun." }
    & winget.exe install --id $Id --exact --accept-package-agreements --accept-source-agreements --disable-interactivity
    if ($LASTEXITCODE -ne 0) { throw "winget failed: $Id ($LASTEXITCODE)" }
    Refresh-Path
}
function Find-Python {
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path $candidate) { return $candidate }
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        try {
            $p = & $py.Source -3.12 -c 'import sys; print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $p -and (Test-Path $p)) { return $p }
        } catch { }
    }
    $p = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($p -and $p.Source -notlike '*WindowsApps*') {
        $version = & $p.Source -c 'import sys; print(int(sys.version_info >= (3,10)))'
        if ($LASTEXITCODE -eq 0 -and $version -eq '1') { return $p.Source }
    }
    return $null
}
Refresh-Path
$Python = Find-Python
if (-not $Python) { Install-Package 'Python.Python.3.12'; $Python = Find-Python }
if (-not $Python) { throw 'Python 3.10+ not found. Open a new terminal and rerun.' }
if (-not (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue)) { Install-Package 'Gyan.FFmpeg' }
if (-not (Get-Command deno.exe -ErrorAction SilentlyContinue)) { Install-Package 'DenoLand.Deno' }
$dirs = @()
foreach ($name in @('ffmpeg.exe','ffprobe.exe','deno.exe')) {
    $cmd = Get-Command $name -ErrorAction Stop
    $dirs += Split-Path $cmd.Source -Parent
}
New-Item -ItemType Directory -Force $App | Out-Null
if (Test-Path (Join-Path $App 'extension\manifest.json')) {
    $backup = Join-Path $App ('backups\' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
    New-Item -ItemType Directory -Force $backup | Out-Null
    Copy-Item (Join-Path $App 'extension') $backup -Recurse
    Copy-Item (Join-Path $App 'host') $backup -Recurse
}
if ((Resolve-Path $PSScriptRoot).Path -ne (Resolve-Path $App).Path) {
    foreach ($part in @('extension','host')) {
        $dest = Join-Path $App $part
        New-Item -ItemType Directory -Force $dest | Out-Null
        Copy-Item (Join-Path $PSScriptRoot "$part\*") $dest -Recurse -Force
    }
    foreach ($file in @('install-windows.bat','install-windows.ps1','update-windows.bat','uninstall-windows.bat','README.md')) { Copy-Item (Join-Path $PSScriptRoot $file) $App -Force }
}
$Venv = Join-Path $App 'venv\Scripts\python.exe'
if (-not (Test-Path $Venv)) { & $Python -m venv (Join-Path $App 'venv'); if ($LASTEXITCODE -ne 0) { throw 'venv failed' } }
& $Venv -m pip install --upgrade 'yt-dlp[default]'
if ($LASTEXITCODE -ne 0) { throw 'yt-dlp installation failed' }
$json = ConvertTo-Json -InputObject @($dirs | Select-Object -Unique) -Compress
[IO.File]::WriteAllText((Join-Path $App 'host\windows-path.json'),$json,(New-Object Text.UTF8Encoding($false)))
& $Venv (Join-Path $App 'host\register_windows.py')
if ($LASTEXITCODE -ne 0) { throw 'Native host registration failed' }
Write-Host "Installed. Load unpacked extension from: $App\extension"
Write-Host 'Open chrome://extensions (or edge://extensions / brave://extensions), enable Developer mode, Load unpacked.'
