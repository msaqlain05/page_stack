"""Tests for the PPT to PDF converter and validators."""

from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from app.config import DEFAULT_OUTPUT_DIR
from app.core.converter import (
    ConversionError,
    ExcelConverter,
    ImageConverter,
    PPTConverter,
    WordConverter,
)
from app.core.validator import (
    collect_excel_files,
    collect_image_files,
    collect_ppt_files,
    collect_word_files,
    is_valid_excel_file,
    is_valid_image_file,
    is_valid_ppt_file,
    is_valid_word_file,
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

    assert resolve_output_path(src) == DEFAULT_OUTPUT_DIR / "slides.pdf"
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


def test_valid_word_files_and_collection(tmp_path: Path) -> None:
    doc = tmp_path / "letter.doc"
    docx = tmp_path / "report.DOCX"
    pdf = tmp_path / "ignore.pdf"
    doc.write_bytes(b"doc")
    docx.write_bytes(b"docx")
    pdf.write_bytes(b"pdf")

    assert is_valid_word_file(doc)
    assert is_valid_word_file(docx)
    assert not is_valid_word_file(pdf)
    assert collect_word_files([docx, tmp_path]) == [docx.resolve(), doc.resolve()]


def test_word_converter_uses_libreoffice_on_non_windows(tmp_path: Path) -> None:
    src = tmp_path / "report.docx"
    src.write_bytes(b"docx")
    out_dir = tmp_path / "out"

    def fake_run(cmd, capture_output, text, check):
        (out_dir / "report.pdf").write_bytes(b"%PDF-1.4")
        return MagicMock(returncode=0, stderr="", stdout="")

    converter = WordConverter()
    with (
        patch("app.core.converter.sys.platform", "linux"),
        patch.object(WordConverter, "_find_soffice", return_value="soffice"),
        patch("app.core.converter.subprocess.run", side_effect=fake_run) as mock_run,
    ):
        result = converter.convert(src, out_dir / "report.pdf")

    assert result == (out_dir / "report.pdf").resolve()
    assert result.is_file()
    mock_run.assert_called_once()


def test_word_converter_rejects_unsupported_extension(tmp_path: Path) -> None:
    bad = tmp_path / "slides.pptx"
    bad.write_bytes(b"pptx")

    converter = WordConverter()
    with pytest.raises(ValueError):
        converter.convert(bad)


def test_image_converter_converts_rgba_png_and_jpg_to_pdf(tmp_path: Path) -> None:
    from PIL import Image
    from pypdf import PdfReader

    png_path = tmp_path / "logo.png"
    jpg_path = tmp_path / "photo.jpg"
    Image.new("RGBA", (120, 80), (255, 0, 0, 128)).save(png_path)
    Image.new("RGB", (200, 150), (0, 128, 255)).save(jpg_path)

    assert is_valid_image_file(png_path)
    assert is_valid_image_file(jpg_path)
    assert collect_image_files([tmp_path]) == [png_path.resolve(), jpg_path.resolve()]

    out_dir = tmp_path / "pdfs"
    converter = ImageConverter()
    results = converter.convert_batch([png_path, jpg_path], output_dir=out_dir)

    assert all(r.success for r in results)
    assert len(PdfReader(str(out_dir / "logo.pdf")).pages) == 1
    assert len(PdfReader(str(out_dir / "photo.pdf")).pages) == 1


def test_missing_office_and_libreoffice_raises_friendly_error(tmp_path: Path) -> None:
    ppt = tmp_path / "deck.pptx"
    ppt.write_bytes(b"ppt")
    converter = PPTConverter()

    with (
        patch("app.core.converter.sys.platform", "win32"),
        patch.object(
            PPTConverter,
            "_convert_with_windows_com",
            side_effect=ConversionError("PowerPoint failed: (-2147221005, 'Invalid class string')"),
        ),
        patch.object(PPTConverter, "_find_soffice", return_value=None),
    ):
        with pytest.raises(ConversionError) as exc_info:
            converter.convert(ppt, tmp_path / "deck.pdf")

    msg = str(exc_info.value)
    assert "Microsoft PowerPoint is not installed" in msg
    assert "LibreOffice was not found" in msg


def test_app_data_and_resource_paths() -> None:
    from app.config import APP_NAME, get_app_data_dir, get_resource_path

    app_data = get_app_data_dir()
    assert app_data.name == APP_NAME
    assert get_resource_path("assets/app.ico").name == "app.ico"


def test_valid_excel_files_and_collection(tmp_path: Path) -> None:
    xls = tmp_path / "budget.xls"
    xlsx = tmp_path / "sheet.XLSX"
    txt = tmp_path / "notes.txt"
    xls.write_bytes(b"xls")
    xlsx.write_bytes(b"xlsx")
    txt.write_text("skip")

    assert is_valid_excel_file(xls)
    assert is_valid_excel_file(xlsx)
    assert not is_valid_excel_file(txt)
    assert collect_excel_files([xlsx, tmp_path]) == [xlsx.resolve(), xls.resolve()]


def test_excel_converter_uses_libreoffice_on_non_windows(tmp_path: Path) -> None:
    src = tmp_path / "financials.xlsx"
    src.write_bytes(b"xlsx")
    out_dir = tmp_path / "out"

    def fake_run(cmd, capture_output, text, check):
        (out_dir / "financials.pdf").write_bytes(b"%PDF-1.4")
        return MagicMock(returncode=0, stderr="", stdout="")

    converter = ExcelConverter()
    with (
        patch("app.core.converter.sys.platform", "linux"),
        patch.object(ExcelConverter, "_find_soffice", return_value="soffice"),
        patch("app.core.converter.subprocess.run", side_effect=fake_run) as mock_run,
    ):
        result = converter.convert(src, out_dir / "financials.pdf")

    assert result == (out_dir / "financials.pdf").resolve()
    assert result.is_file()
    mock_run.assert_called_once()


def test_excel_converter_missing_office_and_libreoffice_error(tmp_path: Path) -> None:
    xlsx = tmp_path / "data.xlsx"
    xlsx.write_bytes(b"xlsx")
    converter = ExcelConverter()

    with (
        patch("app.core.converter.sys.platform", "win32"),
        patch.object(
            ExcelConverter,
            "_convert_with_windows_com",
            side_effect=ConversionError("Excel failed: (-2147221005, 'Invalid class string')"),
        ),
        patch.object(ExcelConverter, "_find_soffice", return_value=None),
    ):
        with pytest.raises(ConversionError) as exc_info:
            converter.convert(xlsx, tmp_path / "data.pdf")

    msg = str(exc_info.value)
    assert "Microsoft Excel is not installed" in msg
    assert "LibreOffice was not found" in msg
