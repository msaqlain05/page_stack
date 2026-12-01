"""PDF merging engine that preserves all pages in exact sequential order."""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from pypdf import PdfReader, PdfWriter

from app.core.validator import is_valid_pdf_file


class PDFMergeError(RuntimeError):
    """Raised when PDF files cannot be merged."""


@dataclass(frozen=True)
class MergeResult:
    """Summary of a completed PDF merge operation."""

    output_path: Path
    file_count: int
    total_pages: int


class PDFMerger:
    """Merges multiple PDFs sequentially without deleting any pages."""

    @staticmethod
    def get_page_count(pdf_path: Path) -> int:
        """Return the number of pages in a PDF file."""
        src = Path(pdf_path).resolve()
        if not is_valid_pdf_file(src):
            raise ValueError(f"Invalid PDF file: {src}")
        reader = PdfReader(str(src))
        return len(reader.pages)

    def merge(
        self,
        input_paths: list[Path],
        output_path: Path,
        on_progress: Callable[[int, int, Path], None] | None = None,
    ) -> MergeResult:
        """Append all pages from each PDF in order (1st, then 2nd, etc.) into one PDF."""
        if not input_paths:
            raise ValueError("At least one PDF file is required to merge.")

        resolved_inputs: list[Path] = []
        for raw_path in input_paths:
            src = Path(raw_path).resolve()
            if not src.exists():
                raise FileNotFoundError(f"PDF file not found: {src}")
            if not is_valid_pdf_file(src):
                raise ValueError(f"Unsupported file type (expected .pdf): {src.name}")
            resolved_inputs.append(src)

        dst = Path(output_path).resolve()
        dst.parent.mkdir(parents=True, exist_ok=True)

        writer = PdfWriter()
        expected_pages = 0
        total_files = len(resolved_inputs)

        try:
            for idx, src in enumerate(resolved_inputs, start=1):
                reader = PdfReader(str(src))
                page_count = len(reader.pages)
                expected_pages += page_count
                for page in reader.pages:
                    writer.add_page(page)

                if on_progress is not None:
                    on_progress(idx, total_files, src)

            with dst.open("wb") as out_file:
                writer.write(out_file)
        except Exception as exc:
            raise PDFMergeError(f"Failed to merge PDFs: {exc}") from exc

        verified_pages = len(PdfReader(str(dst)).pages)
        if verified_pages != expected_pages:
            raise PDFMergeError(
                f"Page count mismatch after merge: expected {expected_pages}, got {verified_pages}"
            )

        return MergeResult(
            output_path=dst,
            file_count=total_files,
            total_pages=verified_pages,
        )
