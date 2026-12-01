"""Tests for sequential, lossless PDF merging."""

from pathlib import Path
from pypdf import PdfReader, PdfWriter
import pytest

from app.core.pdf_merger import PDFMerger
from app.core.validator import collect_pdf_files, is_valid_pdf_file


def _create_pdf(path: Path, page_widths: list[int]) -> Path:
    """Create a real PDF with pages of distinct widths to verify exact page order."""
    writer = PdfWriter()
    for width in page_widths:
        writer.add_blank_page(width=width, height=200)
    with path.open("wb") as f:
        writer.write(f)
    return path


def test_is_valid_pdf_and_collect_pdf_files(tmp_path: Path) -> None:
    p1 = _create_pdf(tmp_path / "one.pdf", [100])
    p2 = _create_pdf(tmp_path / "two.PDF", [200])
    other = tmp_path / "notes.txt"
    other.write_text("ignore")

    assert is_valid_pdf_file(p1)
    assert is_valid_pdf_file(p2)
    assert not is_valid_pdf_file(other)
    assert collect_pdf_files([p2, tmp_path]) == [p2.resolve(), p1.resolve()]


def test_merge_preserves_all_pages_in_exact_order(tmp_path: Path) -> None:
    # 1st PDF: 2 pages (widths 100, 110)
    # 2nd PDF: 3 pages (widths 200, 210, 220)
    # 3rd PDF: 1 page  (width 300)
    pdf1 = _create_pdf(tmp_path / "first.pdf", [100, 110])
    pdf2 = _create_pdf(tmp_path / "second.pdf", [200, 210, 220])
    pdf3 = _create_pdf(tmp_path / "third.pdf", [300])
    out = tmp_path / "out" / "merged.pdf"

    progress = []
    merger = PDFMerger()
    result = merger.merge(
        [pdf1, pdf2, pdf3],
        out,
        on_progress=lambda d, t, p: progress.append((d, t, p.name)),
    )

    assert result.output_path == out.resolve()
    assert result.file_count == 3
    assert result.total_pages == 6
    assert progress == [(1, 3, "first.pdf"), (2, 3, "second.pdf"), (3, 3, "third.pdf")]

    merged_reader = PdfReader(str(out))
    widths = [int(page.mediabox.width) for page in merged_reader.pages]
    assert widths == [100, 110, 200, 210, 220, 300]


def test_get_page_count(tmp_path: Path) -> None:
    pdf = _create_pdf(tmp_path / "deck.pdf", [100, 100, 100, 100])
    assert PDFMerger.get_page_count(pdf) == 4


def test_merge_raises_for_empty_or_missing(tmp_path: Path) -> None:
    merger = PDFMerger()
    with pytest.raises(ValueError):
        merger.merge([], tmp_path / "out.pdf")

    with pytest.raises(FileNotFoundError):
        merger.merge([tmp_path / "missing.pdf"], tmp_path / "out.pdf")
