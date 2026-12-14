# Build the Windows app. Run from the repo root in PowerShell:
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed; not building." }
.\.venv\Scripts\pyinstaller packaging\scd.spec --noconfirm
.\.venv\Scripts\python tools\make_qa_pack.py qa_pack
Write-Host "Built: dist\SteelCompositeDesigner\SteelCompositeDesigner.exe"
