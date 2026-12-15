from pathlib import Path
import os
BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("ROADSENSE_DATA_DIR", BASE_DIR / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "roadsense.db"
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "500"))
SAMPLE_EVERY_SECONDS = float(os.getenv("SAMPLE_EVERY_SECONDS", "1.0"))
MODEL_PATH = Path(os.getenv("ROADSENSE_MODEL", BASE_DIR / "models" / "yolo11n.pt"))
for directory in (DATA_DIR, UPLOAD_DIR, OUTPUT_DIR): directory.mkdir(parents=True, exist_ok=True)
