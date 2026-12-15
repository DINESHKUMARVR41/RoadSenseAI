$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList '-NoExit','-ExecutionPolicy','Bypass','-File',"$root\scripts\start-backend.ps1"
Start-Process powershell -ArgumentList '-NoExit','-ExecutionPolicy','Bypass','-File',"$root\scripts\start-frontend.ps1"
Write-Host "RoadSense AI launched. Frontend: http://127.0.0.1:5173  API docs: http://127.0.0.1:8000/docs"
