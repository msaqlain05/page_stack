"""Input and output path validation helpers."""

from pathlib import Path
from app.config import SUPPORTED_EXTENSIONS


def is_valid_ppt_file(file_path: Path) -> bool:
    """Return True if the file exists and has a supported PowerPoint extension."""
    return file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS


def resolve_output_path(input_path: Path, output_dir: Path | None = None) -> Path:
    """Resolve the destination PDF path for a given PowerPoint file."""
    target_dir = output_dir if output_dir is not None else input_path.parent
    return target_dir / f"{input_path.stem}.pdf"


def collect_ppt_files(paths: list[Path]) -> list[Path]:
    """Collect unique, valid PowerPoint files from a list of files or directories."""
    collected: list[Path] = []
    seen: set[Path] = set()

    for path in paths:
        candidates = (
            sorted(p for p in path.iterdir() if is_valid_ppt_file(p))
            if path.is_dir()
            else [path]
        )
        for item in candidates:
            resolved = item.resolve()
            if is_valid_ppt_file(resolved) and resolved not in seen:
                seen.add(resolved)
                collected.append(resolved)

    return collected
