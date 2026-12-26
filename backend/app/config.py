import os
from pathlib import Path

STORAGE_DIR = Path(os.getenv("TM_STORAGE_DIR", "../storage")).resolve()
UPLOAD_DIR = STORAGE_DIR / "uploads"
OUTPUT_DIR = STORAGE_DIR / "outputs"
MAX_UPLOAD_MB = int(os.getenv("TM_MAX_UPLOAD_MB", "2048"))
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}
for path in (UPLOAD_DIR, OUTPUT_DIR):
    path.mkdir(parents=True, exist_ok=True)
