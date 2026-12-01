"""Application entry point."""

from app.ui.main_window import MainWindow


def main() -> None:
    """Launch the PPT to PDF Converter UI."""
    app = MainWindow()
    app.run()


if __name__ == "__main__":
    main()
