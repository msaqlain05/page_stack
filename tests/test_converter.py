"""Tests for the PPT to PDF converter and validators."""

from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from app.core.converter import ConversionError, PPTConverter
from app.core.validator import (
    collect_ppt_files,
    is_valid_ppt_file,
    resolve_output_path,
)


def test_invalid_nonexistent_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pptx"
    assert not is_valid_ppt_file(missing)


def test_valid_ppt_and_pptx_files(tmp_path: Path) -> None:
    ppt = tmp_path / "deck1.ppt"
    pptx = tmp_path / "deck2.PPTX"
    txt = tmp_path / "notes.txt"
    ppt.write_bytes(b"dummy")
    pptx.write_bytes(b"dummy")
    txt.write_text("hello")

    assert is_valid_ppt_file(ppt)
    assert is_valid_ppt_file(pptx)
    assert not is_valid_ppt_file(txt)


def test_resolve_output_path(tmp_path: Path) -> None:
    src = tmp_path / "slides.pptx"
    out_dir = tmp_path / "pdfs"

    assert resolve_output_path(src) == tmp_path / "slides.pdf"
    assert resolve_output_path(src, out_dir) == out_dir / "slides.pdf"


def test_collect_ppt_files_deduplicates_and_filters(tmp_path: Path) -> None:
    folder = tmp_path / "presentations"
    folder.mkdir()
    a = folder / "a.pptx"
    b = folder / "b.ppt"
    c = folder / "ignore.docx"
    a.write_bytes(b"1")
    b.write_bytes(b"2")
    c.write_bytes(b"3")

    collected = collect_ppt_files([a, folder])
    assert collected == [a.resolve(), b.resolve()]


def test_convert_raises_for_missing_file(tmp_path: Path) -> None:
    converter = PPTConverter()
    with pytest.raises(FileNotFoundError):
        converter.convert(tmp_path / "does_not_exist.pptx")


def test_convert_raises_for_unsupported_extension(tmp_path: Path) -> None:
    bad_file = tmp_path / "readme.txt"
    bad_file.write_text("not a ppt")

    converter = PPTConverter()
    with pytest.raises(ValueError):
        converter.convert(bad_file)


def test_convert_uses_libreoffice_on_non_windows(tmp_path: Path) -> None:
    src = tmp_path / "sample.pptx"
    src.write_bytes(b"ppt")
    out_dir = tmp_path / "out"

    def fake_run(cmd, capture_output, text, check):
        (out_dir / "sample.pdf").write_bytes(b"%PDF-1.4")
        return MagicMock(returncode=0, stderr="", stdout="")

    converter = PPTConverter()
    with (
        patch("app.core.converter.sys.platform", "linux"),
        patch.object(PPTConverter, "_find_soffice", return_value="soffice"),
        patch("app.core.converter.subprocess.run", side_effect=fake_run) as mock_run,
    ):
        result = converter.convert(src, out_dir / "sample.pdf")

    assert result == (out_dir / "sample.pdf").resolve()
    assert result.is_file()
    mock_run.assert_called_once()


def test_convert_batch_reports_progress_and_errors(tmp_path: Path) -> None:
    valid = tmp_path / "good.pptx"
    valid.write_bytes(b"ppt")
    missing = tmp_path / "missing.pptx"
    progress_calls = []

    converter = PPTConverter()
    with patch.object(
        converter, "convert", side_effect=[tmp_path / "good.pdf", ConversionError("boom")]
    ):
        results = converter.convert_batch(
            [valid, missing],
            on_progress=lambda d, t, r: progress_calls.append((d, t, r.success)),
        )

    assert len(results) == 2
    assert results[0].success is True
    assert results[1].success is False
    assert results[1].error == "boom"
    assert progress_calls == [(1, 2, True), (2, 2, False)]
