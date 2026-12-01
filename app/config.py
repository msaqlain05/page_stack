"""Application configuration and constants."""

from pathlib import Path

APP_NAME = "PPT, Word & PDF Studio"
APP_VERSION = "0.5.0"
AUTHOR_NAME = "Saqlain"
GITHUB_URL = "https://github.com/msaqlain05"
WINDOW_SIZE = "920x620"
DEFAULT_OUTPUT_DIR = Path.home() / "Downloads" / APP_NAME
SUPPORTED_EXTENSIONS = (".ppt", ".pptx")
WORD_EXTENSIONS = (".doc", ".docx")
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff")
PDF_EXTENSIONS = (".pdf",)
