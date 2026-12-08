"""Input and output path validation helpers."""

from pathlib import Path
from app.config import (
    DEFAULT_OUTPUT_DIR,
    EXCEL_EXTENSIONS,
    IMAGE_EXTENSIONS,
    PDF_EXTENSIONS,
    SUPPORTED_EXTENSIONS,
    WORD_EXTENSIONS,
)


def _has_extension(file_path: Path, extensions: tuple[str, ...]) -> bool:
    """Return True if the file exists and matches one of the allowed extensions."""
    return file_path.is_file() and file_path.suffix.lower() in extensions


def is_valid_ppt_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported PowerPoint extension."""
    return _has_extension(file_path, SUPPORTED_EXTENSIONS)


def is_valid_word_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported Word extension."""
    return _has_extension(file_path, WORD_EXTENSIONS)


def is_valid_pdf_file(file_path: Path) -> bool:
    """Return True if the file exists and has a .pdf extension."""
    return _has_extension(file_path, PDF_EXTENSIONS)


def resolve_output_path(input_path: Path, output_dir: Path | None = None) -> Path:
    """Resolve the destination PDF path for a given document file."""
    target_dir = output_dir if output_dir is not None else DEFAULT_OUTPUT_DIR
    return target_dir / f"{input_path.stem}.pdf"


def _collect_files(paths: list[Path], extensions: tuple[str, ...]) -> list[Path]:
    """Collect unique files matching extensions from files or directories, preserving order."""
    collected: list[Path] = []
    seen: set[Path] = set()

    for path in paths:
        candidates = (
            sorted(p for p in path.iterdir() if _has_extension(p, extensions))
            if path.is_dir()
            else [path]
        )
        for item in candidates:
            resolved = item.resolve()
            if _has_extension(resolved, extensions) and resolved not in seen:
                seen.add(resolved)
                collected.append(resolved)

    return collected


def collect_ppt_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid PowerPoint files from a list of files or directories."""
    return _collect_files(paths, SUPPORTED_EXTENSIONS)


def collect_word_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid Word files from a list of files or directories."""
    return _collect_files(paths, WORD_EXTENSIONS)


def collect_pdf_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid PDF files from a list of files or directories."""
    return _collect_files(paths, PDF_EXTENSIONS)


def is_valid_image_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported image extension."""
    return _has_extension(file_path, IMAGE_EXTENSIONS)


def collect_image_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid image files from a list of files or directories."""
    return _collect_files(paths, IMAGE_EXTENSIONS)


def is_valid_excel_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported Excel extension."""
    return _has_extension(file_path, EXCEL_EXTENSIONS)


def collect_excel_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid Excel files from a list of files or directories."""
    return _collect_files(paths, EXCEL_EXTENSIONS)
