$ErrorActionPreference = "Stop"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host " Qodely Studio — Windows .exe Build (PyInstaller)" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3.11+ wurde nicht gefunden. Bitte installiere Python für Windows."
    exit 1
}

if (-not (Test-Path ".venv-build")) {
    Write-Host "[1/4] Erstelle saubere Build-Umgebung (.venv-build)..."
    python -m venv .venv-build
}

$VenvPython = Join-Path $ProjectRoot ".venv-build\Scripts\python.exe"
$PyInstaller = Join-Path $ProjectRoot ".venv-build\Scripts\pyinstaller.exe"

Write-Host "[2/4] Installiere Qodely-Cheap inkl. Desktop-UI (pywebview) und PyInstaller..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e ".[build]"

Write-Host "[3/4] Aktualisiere Registry-Dokumentation..."
& $VenvPython -m qodely_cheap.cli docs

Write-Host "[4/4] Baue dist\QodelyStudio.exe..."
& $PyInstaller --clean --noconfirm packaging\qodely_studio.spec

$ExePath = Join-Path $ProjectRoot "dist\QodelyStudio.exe"
if (-not (Test-Path $ExePath)) {
    Write-Error "Build fehlgeschlagen: $ExePath wurde nicht erzeugt."
    exit 1
}

Write-Host ""
Write-Host "FERTIG! QodelyStudio.exe wurde erfolgreich gebaut:" -ForegroundColor Green
Write-Host "  $ExePath" -ForegroundColor Green
