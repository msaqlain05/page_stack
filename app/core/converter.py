"""PPT/PPTX to PDF conversion engine."""

from pathlib import Path


class PPTConverter:
    """Handles converting PowerPoint presentations to PDF."""

    def convert(self, input_path: Path, output_path: Path) -> Path:
        """Convert a single PPT/PPTX file to PDF."""
        raise NotImplementedError("Conversion logic not implemented yet.")
