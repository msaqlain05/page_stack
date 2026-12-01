"""PPT/PPTX to PDF conversion engine."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Callable

from app.core.validator import is_valid_ppt_file, resolve_output_path

PP_SAVE_AS_PDF = 32


class ConversionError(RuntimeError):
    """Raised when a PowerPoint file cannot be converted to PDF."""


@dataclass(frozen=True)
class ConversionResult:
    """Result of converting a single PowerPoint file."""

    input_path: Path
    output_path: Path | None
    success: bool
    error: str | None = None


class PPTConverter:
    """Handles converting PowerPoint presentations to PDF."""

    def convert(self, input_path: Path, output_path: Path | None = None) -> Path:
        """Convert a single PPT/PPTX file to PDF and return the output path."""
        src = Path(input_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        if not is_valid_ppt_file(src):
            raise ValueError(f"Unsupported file type: {src.suffix}")

        dst = (
            Path(output_path).resolve()
            if output_path is not None
            else resolve_output_path(src)
        )
        dst.parent.mkdir(parents=True, exist_ok=True)

        if sys.platform == "win32":
            try:
                return self._convert_with_powerpoint(src, dst)
            except ConversionError:
                if self._find_soffice() is None:
                    raise
                return self._convert_with_libreoffice(src, dst)

        return self._convert_with_libreoffice(src, dst)

    def convert_batch(
        self,
        input_paths: list[Path],
        output_dir: Path | None = None,
        on_progress: Callable[[int, int, ConversionResult], None] | None = None,
    ) -> list[ConversionResult]:
        """Convert multiple PowerPoint files and optionally report progress."""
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

    def _convert_with_powerpoint(self, src: Path, dst: Path) -> Path:
        """Convert using Microsoft PowerPoint COM automation on Windows."""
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

    @staticmethod
    def _find_soffice() -> str | None:
        """Locate LibreOffice soffice executable if installed."""
        found = shutil.which("soffice") or shutil.which("libreoffice")
        if found:
            return found

        windows_candidate = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")
        if windows_candidate.is_file():
            return str(windows_candidate)
        return None

    def _convert_with_libreoffice(self, src: Path, dst: Path) -> Path:
        """Convert using LibreOffice headless CLI."""
        soffice = self._find_soffice()
        if soffice is None:
            raise ConversionError(
                "Neither Microsoft PowerPoint nor LibreOffice was found."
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
