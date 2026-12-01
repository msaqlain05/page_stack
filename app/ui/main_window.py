"""Main application window."""

from app.config import APP_NAME, WINDOW_SIZE


class MainWindow:
    """Main GUI window for the PPT to PDF Converter."""

    def __init__(self) -> None:
        self.title = APP_NAME
        self.geometry = WINDOW_SIZE

    def run(self) -> None:
        """Start the UI event loop."""
        raise NotImplementedError("UI implementation not built yet.")
