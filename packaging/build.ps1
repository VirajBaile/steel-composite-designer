# Build the Windows app. Run from the repo root in PowerShell:
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1 [-DistPath dist]
param([string]$DistPath = "dist")
$ErrorActionPreference = "Stop"
$exeDir = Join-Path $DistPath "SteelCompositeDesigner"
$running = Get-Process SteelCompositeDesigner -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith((Resolve-Path -LiteralPath . ).Path) }
if ($running -and (Test-Path $exeDir)) {
    throw "Steel Composite Designer is running from $exeDir. Close it, or build elsewhere with -DistPath."
}
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed; not building." }
# --clean: files unpacked from a zip keep old timestamps, so PyInstaller's cache would reuse old code.
.\.venv\Scripts\pyinstaller packaging\scd.spec --noconfirm --clean --distpath $DistPath
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed; the app was not built." }
.\.venv\Scripts\python tools\make_qa_pack.py qa_pack
Write-Host "Built: $exeDir\SteelCompositeDesigner.exe"
