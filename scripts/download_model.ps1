$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location "$root\backend"
& "$root\backend\.venv\Scripts\python.exe" -m pip install "ultralytics==8.3.152"
@'
from pathlib import Path
from ultralytics import YOLO
root=Path.cwd().parent
models=root/"models"
models.mkdir(exist_ok=True)
YOLO("yolo11n.pt")
source=Path("yolo11n.pt")
if source.exists():
    source.replace(models/"yolo11n.pt")
print("YOLO11n weights saved to models/yolo11n.pt")
'@ | & "$root\backend\.venv\Scripts\python.exe" -
