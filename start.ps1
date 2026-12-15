$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList '-NoExit','-ExecutionPolicy','Bypass','-Command',"Set-Location '$root\backend'; if (-not (Test-Path .venv)) { py -3.11 -m venv .venv }; .\.venv\Scripts\Activate.ps1; python -m pip install --upgrade pip; pip install -r requirements.txt; uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList '-NoExit','-ExecutionPolicy','Bypass','-Command',"Set-Location '$root\frontend'; npm install; npm run dev"
Write-Host "RoadSense AI startup windows launched. Frontend: http://127.0.0.1:5173  API docs: http://127.0.0.1:8000/docs"
