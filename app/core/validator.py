"""Input and output path validation helpers."""

from pathlib import Path
from app.config import SUPPORTED_EXTENSIONS


def is_valid_ppt_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported PowerPoint extension."""
    return file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS
