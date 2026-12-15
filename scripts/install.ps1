$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
py -3.11 --version
if (-not (Test-Path "$root\backend\.venv")) { py -3.11 -m venv "$root\backend\.venv" }
& "$root\backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$root\backend\.venv\Scripts\python.exe" -m pip install -r "$root\backend\requirements.txt"
Set-Location "$root\frontend"
npm ci
Write-Host "Dependencies installed. Optional YOLO11n setup is separate; review its licence before installing."
