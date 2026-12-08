"""Office documents (PPT/PPTX and DOC/DOCX) to PDF conversion engines."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Callable

from app.config import (
    EXCEL_EXTENSIONS,
    IMAGE_EXTENSIONS,
    SUPPORTED_EXTENSIONS,
    WORD_EXTENSIONS,
)
from app.core.validator import resolve_output_path

PP_SAVE_AS_PDF = 32
WD_FORMAT_PDF = 17


class ConversionError(RuntimeError):
    """Raised when a document cannot be converted to PDF."""


@dataclass(frozen=True)
class ConversionResult:
    """Result of converting a single document file."""

    input_path: Path
    output_path: Path | None
    success: bool
    error: str | None = None


class _BaseOfficeConverter:
    """Shared batch conversion and LibreOffice fallback logic."""

    supported_extensions: tuple[str, ...] = ()
    office_app_name: str = "Microsoft Office"

    def convert(self, input_path: Path, output_path: Path | None = None) -> Path:
        """Convert a single supported office file to PDF and return the output path."""
        src = Path(input_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        if not src.is_file() or src.suffix.lower() not in self.supported_extensions:
            raise ValueError(f"Unsupported file type: {src.suffix}")

        dst = (
            Path(output_path).resolve()
            if output_path is not None
            else resolve_output_path(src)
        )
        dst.parent.mkdir(parents=True, exist_ok=True)

        if sys.platform == "win32":
            try:
                return self._convert_with_windows_com(src, dst)
            except ConversionError as com_err:
                if self._find_soffice() is None:
                    raise ConversionError(
                        self._format_missing_office_message(com_err)
                    ) from com_err
                return self._convert_with_libreoffice(src, dst)

        return self._convert_with_libreoffice(src, dst)

    def _format_missing_office_message(self, com_err: ConversionError) -> str:
        """Return a clear, user-friendly message when Office and LibreOffice are missing."""
        detail = str(com_err)
        missing_indicators = (
            "Invalid class string",
            "Class not registered",
            "-2147221005",
            "-2147221164",
            "pywin32 is required",
        )
        exts = ", ".join(self.supported_extensions)
        if any(token in detail for token in missing_indicators):
            return (
                f"{self.office_app_name} is not installed on this computer, and LibreOffice was not found. "
                f"Please install {self.office_app_name} or LibreOffice to convert {exts} files."
            )
        return (
            f"{detail}\n\n"
            f"LibreOffice fallback is also unavailable because LibreOffice was not found."
        )

    def convert_batch(
        self,
        input_paths: list[Path],
        output_dir: Path | None = None,
        on_progress: Callable[[int, int, ConversionResult], None] | None = None,
    ) -> list[ConversionResult]:
        """Convert multiple files and optionally report per-file progress."""
        results: list[ConversionResult] = []
        total = len(input_paths)

        for idx, raw_path in enumerate(input_paths, start=1):
            src = Path(raw_path)
            dst = resolve_output_path(src, output_dir)
            try:
                converted = self.convert(src, dst)
                result = ConversionResult(
                    input_path=src, output_path=converted, success=True
                )
            except Exception as exc:
                result = ConversionResult(
                    input_path=src, output_path=None, success=False, error=str(exc)
                )

            results.append(result)
            if on_progress is not None:
                on_progress(idx, total, result)

        return results

    def _convert_with_windows_com(self, src: Path, dst: Path) -> Path:
        """Convert using Windows COM automation (implemented by subclasses)."""
        raise NotImplementedError

    @staticmethod
    def _find_soffice() -> str | None:
        """Locate LibreOffice soffice executable if installed."""
        found = shutil.which("soffice") or shutil.which("libreoffice")
        if found:
            return found

        for candidate in (
            Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
            Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
        ):
            if candidate.is_file():
                return str(candidate)
        return None

    def _convert_with_libreoffice(self, src: Path, dst: Path) -> Path:
        """Convert using LibreOffice headless CLI."""
        soffice = self._find_soffice()
        if soffice is None:
            raise ConversionError(
                "Neither Microsoft Office nor LibreOffice was found."
            )

        cmd = [
            soffice,
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(dst.parent),
            str(src),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip() or "Unknown error"
            raise ConversionError(f"LibreOffice conversion failed: {detail}")

        generated = dst.parent / f"{src.stem}.pdf"
        if not generated.is_file():
            raise ConversionError(f"Expected PDF was not created: {generated}")
        if generated.resolve() != dst.resolve():
            generated.replace(dst)
        return dst


class PPTConverter(_BaseOfficeConverter):
    """Handles converting PowerPoint (.ppt, .pptx) presentations to PDF."""

    supported_extensions = SUPPORTED_EXTENSIONS
    office_app_name = "Microsoft PowerPoint"

    def _convert_with_windows_com(self, src: Path, dst: Path) -> Path:
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise ConversionError(
                "pywin32 is required for PowerPoint COM conversion on Windows."
            ) from exc

        pythoncom.CoInitialize()
        powerpoint = None
        presentation = None
        try:
            powerpoint = win32com.client.DispatchEx("PowerPoint.Application")
            presentation = powerpoint.Presentations.Open(
                str(src), ReadOnly=True, Untitled=False, WithWindow=False
            )
            presentation.SaveAs(str(dst), PP_SAVE_AS_PDF)
            return dst
        except Exception as exc:
            raise ConversionError(
                f"PowerPoint failed to convert '{src.name}': {exc}"
            ) from exc
        finally:
            if presentation is not None:
                try:
                    presentation.Close()
                except Exception:
                    pass
            if powerpoint is not None:
                try:
                    powerpoint.Quit()
                except Exception:
                    pass
            pythoncom.CoUninitialize()


class WordConverter(_BaseOfficeConverter):
    """Handles converting Word (.doc, .docx) documents to PDF."""

    supported_extensions = WORD_EXTENSIONS
    office_app_name = "Microsoft Word"

    def _convert_with_windows_com(self, src: Path, dst: Path) -> Path:
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise ConversionError(
                "pywin32 is required for Word COM conversion on Windows."
            ) from exc

        pythoncom.CoInitialize()
        word = None
        document = None
        try:
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            document = word.Documents.Open(str(src), ReadOnly=True)
            document.SaveAs2(str(dst), FileFormat=WD_FORMAT_PDF)
            return dst
        except Exception as exc:
            raise ConversionError(
                f"Word failed to convert '{src.name}': {exc}"
            ) from exc
        finally:
            if document is not None:
                try:
                    document.Close(SaveChanges=False)
                except Exception:
                    pass
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
            pythoncom.CoUninitialize()


class ExcelConverter(_BaseOfficeConverter):
    """Handles converting Excel (.xls, .xlsx) workbooks to PDF."""

    supported_extensions = EXCEL_EXTENSIONS
    office_app_name = "Microsoft Excel"

    def _convert_with_windows_com(self, src: Path, dst: Path) -> Path:
        try:
            import pythoncom
            import win32com.client
        except ImportError as exc:
            raise ConversionError(
                "pywin32 is required for Excel COM conversion on Windows."
            ) from exc

        pythoncom.CoInitialize()
        excel = None
        workbook = None
        try:
            excel = win32com.client.DispatchEx("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False
            workbook = excel.Workbooks.Open(str(src), ReadOnly=True)
            workbook.ExportAsFixedFormat(0, str(dst))
            return dst
        except Exception as exc:
            raise ConversionError(
                f"Excel failed to convert '{src.name}': {exc}"
            ) from exc
        finally:
            if workbook is not None:
                try:
                    workbook.Close(SaveChanges=False)
                except Exception:
                    pass
            if excel is not None:
                try:
                    excel.Quit()
                except Exception:
                    pass
            pythoncom.CoUninitialize()


class ImageConverter(_BaseOfficeConverter):
    """Handles converting image files (.png, .jpg, .webp, etc.) to PDF."""

    supported_extensions = IMAGE_EXTENSIONS

    def convert(self, input_path: Path, output_path: Path | None = None) -> Path:
        """Convert a single image file to an RGB PDF and return the output path."""
        src = Path(input_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        if not src.is_file() or src.suffix.lower() not in self.supported_extensions:
            raise ValueError(f"Unsupported file type: {src.suffix}")

        dst = (
            Path(output_path).resolve()
            if output_path is not None
            else resolve_output_path(src)
        )
        dst.parent.mkdir(parents=True, exist_ok=True)

        from PIL import Image

        with Image.open(src) as img:
            rgb = self._to_rgb(img)
            rgb.save(dst, "PDF", resolution=100.0)
        return dst

    @staticmethod
    def _to_rgb(img) -> "Image.Image":
        """Convert any image mode (including RGBA/palette) onto a white RGB canvas."""
        from PIL import Image

        if img.mode in ("RGBA", "LA") or (
            img.mode == "P" and "transparency" in img.info
        ):
            rgba = img.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.split()[3])
            return background
        return img.convert("RGB") if img.mode != "RGB" else img
