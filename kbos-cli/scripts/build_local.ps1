$ErrorActionPreference = "Stop"

# Local build script for Windows.
# Produces a single-file executable under dist\\.

$RootDir = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RootDir

python -m pip install -U pip | Out-Null
python -m pip install -e ".[build]" | Out-Null

if (Test-Path build) { Remove-Item -Recurse -Force build }
if (Test-Path dist) { Remove-Item -Recurse -Force dist }

pyinstaller `
  --noconfirm `
  --clean `
  --onefile `
  --name kbos `
  kbos_entry.py

Write-Host "Built: $RootDir\\dist\\kbos.exe"
