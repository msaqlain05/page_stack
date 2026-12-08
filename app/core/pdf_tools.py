"""PDF to Image export and PDF compression engines powered by PyMuPDF and Pillow."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Callable

from app.config import DEFAULT_OUTPUT_DIR, PDF_EXTENSIONS


@dataclass(frozen=True)
class PDFToImageResult:
    """Result of exporting a PDF file's pages to images."""

    input_path: Path
    output_files: tuple[Path, ...]
    page_count: int
    success: bool
    error: str | None = None


@dataclass(frozen=True)
class CompressResult:
    """Result of compressing a single PDF file."""

    input_path: Path
    output_path: Path | None
    original_size: int
    compressed_size: int
    success: bool
    error: str | None = None


class PDFToImageConverter:
    """Export each page of a PDF document to PNG or JPG images."""

    SUPPORTED_FORMATS = ("PNG", "JPG")

    def convert(
        self,
        input_path: Path,
        output_dir: Path | None = None,
        image_format: str = "PNG",
        dpi: int = 150,
    ) -> list[Path]:
        """Render every page of input_path to images and return their paths."""
        src = Path(input_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        if not src.is_file() or src.suffix.lower() not in PDF_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {src.suffix}")

        fmt = image_format.strip().upper()
        if fmt == "JPEG":
            fmt = "JPG"
        if fmt not in self.SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported image format: {image_format}")
        if dpi < 72 or dpi > 600:
            raise ValueError("DPI must be between 72 and 600.")

        target_dir = (
            Path(output_dir).resolve()
            if output_dir is not None
            else DEFAULT_OUTPUT_DIR / f"{src.stem}_images"
        )
        target_dir.mkdir(parents=True, exist_ok=True)

        import pymupdf

        zoom = dpi / 72.0
        matrix = pymupdf.Matrix(zoom, zoom)
        ext = "png" if fmt == "PNG" else "jpg"
        created: list[Path] = []

        with pymupdf.open(str(src)) as doc:
            for idx, page in enumerate(doc, start=1):
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                out_file = target_dir / f"{src.stem}_page_{idx:03d}.{ext}"
                if fmt == "PNG":
                    pix.save(str(out_file))
                else:
                    from PIL import Image

                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    img.save(out_file, "JPEG", quality=90, optimize=True)
                created.append(out_file)

        return created

    def convert_batch(
        self,
        input_paths: list[Path],
        output_dir: Path | None = None,
        image_format: str = "PNG",
        dpi: int = 150,
        on_progress: Callable[[int, int, PDFToImageResult], None] | None = None,
    ) -> list[PDFToImageResult]:
        """Export multiple PDFs to images and optionally report per-file progress."""
        results: list[PDFToImageResult] = []
        total = len(input_paths)
        base_dir = Path(output_dir).resolve() if output_dir is not None else DEFAULT_OUTPUT_DIR

        for idx, raw_path in enumerate(input_paths, start=1):
            src = Path(raw_path)
            per_pdf_dir = base_dir / f"{src.stem}_images"
            try:
                files = self.convert(
                    src, output_dir=per_pdf_dir, image_format=image_format, dpi=dpi
                )
                result = PDFToImageResult(
                    input_path=src,
                    output_files=tuple(files),
                    page_count=len(files),
                    success=True,
                )
            except Exception as exc:
                result = PDFToImageResult(
                    input_path=src,
                    output_files=(),
                    page_count=0,
                    success=False,
                    error=str(exc),
                )

            results.append(result)
            if on_progress is not None:
                on_progress(idx, total, result)

        return results


class PDFCompressor:
    """Compress PDF files by downscaling embedded images and optimizing streams."""

    QUALITY_PRESETS: dict[str, tuple[int, int]] = {
        "low": (1200, 55),
        "medium": (1600, 75),
        "high": (2400, 88),
    }

    def compress(
        self,
        input_path: Path,
        output_path: Path | None = None,
        quality: str = "medium",
    ) -> CompressResult:
        """Compress a single PDF file and return size metrics."""
        src = Path(input_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        if not src.is_file() or src.suffix.lower() not in PDF_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {src.suffix}")

        preset_key = quality.strip().lower()
        if preset_key not in self.QUALITY_PRESETS:
            raise ValueError(f"Unsupported compression quality: {quality}")

        max_dim, jpeg_quality = self.QUALITY_PRESETS[preset_key]
        dst = (
            Path(output_path).resolve()
            if output_path is not None
            else (DEFAULT_OUTPUT_DIR / f"{src.stem}_compressed.pdf").resolve()
        )
        dst.parent.mkdir(parents=True, exist_ok=True)
        original_size = src.stat().st_size

        import pymupdf
        from PIL import Image

        with pymupdf.open(str(src)) as doc:
            seen_xrefs: set[int] = set()
            for page in doc:
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        extracted = doc.extract_image(xref)
                        raw_bytes = extracted.get("image")
                        if not raw_bytes:
                            continue
                        with Image.open(BytesIO(raw_bytes)) as pil_img:
                            if pil_img.mode in ("RGBA", "LA", "P"):
                                pil_img = pil_img.convert("RGB")
                            elif pil_img.mode != "RGB":
                                pil_img = pil_img.convert("RGB")

                            width, height = pil_img.size
                            if max(width, height) > max_dim:
                                pil_img.thumbnail(
                                    (max_dim, max_dim), Image.Resampling.LANCZOS
                                )

                            buf = BytesIO()
                            pil_img.save(buf, "JPEG", quality=jpeg_quality, optimize=True)
                            compressed_bytes = buf.getvalue()

                        if len(compressed_bytes) < len(raw_bytes):
                            page.replace_image(xref, stream=compressed_bytes)
                    except Exception:
                        continue

            doc.save(str(dst), garbage=4, deflate=True, clean=True)

        compressed_size = dst.stat().st_size
        return CompressResult(
            input_path=src,
            output_path=dst,
            original_size=original_size,
            compressed_size=compressed_size,
            success=True,
        )

    def compress_batch(
        self,
        input_paths: list[Path],
        output_dir: Path | None = None,
        quality: str = "medium",
        on_progress: Callable[[int, int, CompressResult], None] | None = None,
    ) -> list[CompressResult]:
        """Compress multiple PDFs and optionally report per-file progress."""
        results: list[CompressResult] = []
        total = len(input_paths)
        target_dir = Path(output_dir).resolve() if output_dir is not None else DEFAULT_OUTPUT_DIR

        for idx, raw_path in enumerate(input_paths, start=1):
            src = Path(raw_path)
            dst = target_dir / f"{src.stem}_compressed.pdf"
            try:
                result = self.compress(src, output_path=dst, quality=quality)
            except Exception as exc:
                orig = src.stat().st_size if src.is_file() else 0
                result = CompressResult(
                    input_path=src,
                    output_path=None,
                    original_size=orig,
                    compressed_size=0,
                    success=False,
                    error=str(exc),
                )

            results.append(result)
            if on_progress is not None:
                on_progress(idx, total, result)

        return results
