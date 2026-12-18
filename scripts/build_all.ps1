$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$BinariesDir = Join-Path $Root "src-tauri\binaries"

Write-Host "=== 1. Building Python FastAPI Sidecar (PyInstaller) ==="
Push-Location $BackendDir
try {
    & "$BackendDir\.venv\Scripts\pyinstaller.exe" --clean --noconfirm "$BackendDir\insightiq_backend.spec"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
} finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $BinariesDir | Out-Null
$BuiltExe = Join-Path $BackendDir "dist\insightiq-backend.exe"
if (!(Test-Path $BuiltExe)) { throw "Missing compiled sidecar at $BuiltExe" }

# Copy for both GNU and MSVC Tauri target triples so either toolchain finds it cleanly
Copy-Item $BuiltExe (Join-Path $BinariesDir "insightiq-backend-x86_64-pc-windows-gnu.exe") -Force
Copy-Item $BuiltExe (Join-Path $BinariesDir "insightiq-backend-x86_64-pc-windows-msvc.exe") -Force
Write-Host "Sidecar placed in src-tauri/binaries/."

Write-Host "=== 2. Building Frontend + Tauri Windows Application & NSIS Installer ==="
Push-Location $Root
try {
    $env:PATH = "$env:USERPROFILE\.cargo\bin;" + $env:PATH
    npm run tauri build -- --target x86_64-pc-windows-gnu
    if ($LASTEXITCODE -ne 0) { throw "Tauri build failed." }
} finally {
    Pop-Location
}

Write-Host "=== Build Complete ==="
Get-ChildItem "$Root\src-tauri\target\x86_64-pc-windows-gnu\release" -Filter "insightiq.exe" -ErrorAction SilentlyContinue
Get-ChildItem "$Root\src-tauri\target\x86_64-pc-windows-gnu\release\bundle\nsis" -Filter "*.exe" -ErrorAction SilentlyContinue
