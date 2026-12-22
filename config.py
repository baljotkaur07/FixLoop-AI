
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parent

# Application settings
APP_NAME = "FixLoop AI"
DEBUG = True

# Upload settings
UPLOAD_FOLDER = BASE_DIR / "uploads"
REPORT_FOLDER = BASE_DIR / "reports"

MAX_CONTENT_LENGTH = 20 * 1024 * 1024  # 20 MB

# Allowed project format
ALLOWED_EXTENSIONS = {".zip"}

# Create required directories
UPLOAD_FOLDER.mkdir(exist_ok=True)
REPORT_FOLDER.mkdir(exist_ok=True)
