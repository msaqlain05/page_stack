"""Application configuration and constants."""

import json
import os
from pathlib import Path
import sys

APP_NAME = "PageStack"
APP_VERSION = "0.5.0"
AUTHOR_NAME = "Saqlain"
GITHUB_URL = "https://github.com/msaqlain05"
WINDOW_SIZE = "920x620"
DEFAULT_OUTPUT_DIR = Path.home() / "Downloads" / APP_NAME
SUPPORTED_EXTENSIONS = (".ppt", ".pptx")
WORD_EXTENSIONS = (".doc", ".docx")
EXCEL_EXTENSIONS = (".xls", ".xlsx")
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")
PDF_EXTENSIONS = (".pdf",)


def get_app_data_dir() -> Path:
    """Return a user-writable directory for application data and settings."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
    else:
        root = Path.home() / ".local" / "share"
    return root / APP_NAME


def get_resource_path(relative_path: str) -> Path:
    """Resolve a bundled resource path in both development and PyInstaller builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = Path(sys._MEIPASS)
    else:
        base_dir = Path(__file__).resolve().parent.parent
    return base_dir / relative_path


APP_DATA_DIR = get_app_data_dir()
SETTINGS_FILE = APP_DATA_DIR / "settings.json"


def load_settings() -> dict[str, str]:
    """Load persisted user settings from the user-writable app data directory."""
    try:
        if SETTINGS_FILE.is_file():
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def save_settings(settings: dict[str, str]) -> None:
    """Persist user settings to the user-writable app data directory."""
    try:
        APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    except Exception:
        pass
