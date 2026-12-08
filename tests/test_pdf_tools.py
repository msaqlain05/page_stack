"""Tests for PDF to Image export and PDF compression engines."""

from pathlib import Path
from PIL import Image
import pytest

from app.core.pdf_tools import PDFCompressor, PDFToImageConverter


def _create_sample_pdf_with_images(path: Path, pages: int = 2) -> Path:
    """Create a multi-page PDF containing large uncompressed-style RGB images."""
    import pymupdf

    doc = pymupdf.open()
    for idx in range(pages):
        page = doc.new_page(width=612, height=792)
        img = Image.new("RGB", (2400, 1800), (40 * (idx + 1), 120, 200))
        img_path = path.parent / f"_tmp_img_{idx}.png"
        img.save(img_path, "PNG")
        page.insert_image(pymupdf.Rect(50, 50, 560, 440), filename=str(img_path))
        page.insert_text((50, 500), f"Page {idx + 1}")
    doc.save(str(path))
    doc.close()
    return path


def test_pdf_to_image_exports_png_and_jpg(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf_with_images(tmp_path / "deck.pdf", pages=2)
    converter = PDFToImageConverter()

    png_out = tmp_path / "png_out"
    png_files = converter.convert(pdf_path, output_dir=png_out, image_format="PNG", dpi=100)
    assert len(png_files) == 2
    assert all(p.is_file() and p.suffix == ".png" for p in png_files)

    jpg_out = tmp_path / "jpg_out"
    jpg_files = converter.convert(pdf_path, output_dir=jpg_out, image_format="JPG", dpi=100)
    assert len(jpg_files) == 2
    assert all(p.is_file() and p.suffix == ".jpg" for p in jpg_files)


def test_pdf_to_image_batch_reports_progress(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf_with_images(tmp_path / "report.pdf", pages=2)
    converter = PDFToImageConverter()
    progress_calls = []

    results = converter.convert_batch(
        [pdf_path, tmp_path / "missing.pdf"],
        output_dir=tmp_path / "batch",
        image_format="PNG",
        dpi=100,
        on_progress=lambda d, t, r: progress_calls.append((d, t, r.success, r.page_count)),
    )

    assert len(results) == 2
    assert results[0].success is True
    assert results[0].page_count == 2
    assert results[1].success is False
    assert progress_calls == [(1, 2, True, 2), (2, 2, False, 0)]


def test_pdf_to_image_rejects_invalid_inputs(tmp_path: Path) -> None:
    converter = PDFToImageConverter()
    with pytest.raises(FileNotFoundError):
        converter.convert(tmp_path / "nope.pdf")

    bad_file = tmp_path / "notes.txt"
    bad_file.write_text("hi")
    with pytest.raises(ValueError):
        converter.convert(bad_file)


def test_pdf_compressor_reduces_size_and_preserves_pages(tmp_path: Path) -> None:
    import pymupdf

    pdf_path = _create_sample_pdf_with_images(tmp_path / "heavy.pdf", pages=2)
    out_path = tmp_path / "heavy_compressed.pdf"

    compressor = PDFCompressor()
    result = compressor.compress(pdf_path, output_path=out_path, quality="low")

    assert result.success is True
    assert out_path.is_file()
    assert result.compressed_size < result.original_size

    with pymupdf.open(str(out_path)) as doc:
        assert len(doc) == 2


def test_pdf_compressor_batch_handles_errors(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf_with_images(tmp_path / "doc.pdf", pages=1)
    compressor = PDFCompressor()

    results = compressor.compress_batch(
        [pdf_path, tmp_path / "missing.pdf"],
        output_dir=tmp_path / "compressed",
        quality="medium",
    )

    assert len(results) == 2
    assert results[0].success is True
    assert results[0].output_path is not None and results[0].output_path.is_file()
    assert results[1].success is False
