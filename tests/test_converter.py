"""Tests for the PPT to PDF converter."""

from pathlib import Path
from app.core.validator import is_valid_ppt_file


def test_invalid_nonexistent_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pptx"
    assert not is_valid_ppt_file(missing)
