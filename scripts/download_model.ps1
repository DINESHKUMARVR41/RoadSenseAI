# Optional model acquisition. This downloads weights through Ultralytics on first inference.
# Review AGPL-3.0 obligations before enabling the detector in a distributed project.
Set-Location (Join-Path $PSScriptRoot "..ackend")
py -3.11 -m pip install "ultralytics==8.3.152"
@'
from ultralytics import YOLO
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"models"
p.mkdir(exist_ok=True)
model=YOLO("yolo11n.pt")
model.export(format="onnx") if False else None
src=Path("yolo11n.pt")
if src.exists(): src.replace(p/"yolo11n.pt")
print("Model package initialised. Check models/yolo11n.pt; if absent, allow first inference to download it.")
'@ | python -
