# PageStack

A Python desktop application with a modern card-based UI for converting PowerPoint (`.ppt`, `.pptx`), Word (`.doc`, `.docx`), and images (`.png`, `.jpg`, `.webp`, etc.) to PDF, and merging multiple PDFs in exact order without losing a single page.

**GitHub:** [msaqlain05](https://github.com/msaqlain05)

## Project Structure

```text
.
├── app/
│   ├── __init__.py
│   ├── config.py            # Application settings and constants
│   ├── main.py              # Application entry point
│   ├── core/
│   │   ├── __init__.py
│   │   ├── converter.py     # PPT/Word/Image to PDF conversion logic
│   │   ├── pdf_merger.py    # Ordered PDF merging engine
│   │   └── validator.py     # Input/output validation helpers
│   └── ui/
│       ├── __init__.py
│       ├── components.py    # Reusable UI widgets
│       └── main_window.py   # Main application window
├── assets/
│   └── app.ico              # Windows application icon
├── tests/
│   ├── __init__.py
│   ├── test_converter.py    # Unit tests
│   └── test_pdf_merger.py   # PDF merger unit tests
├── .gitignore
├── installer.iss            # Inno Setup installer script
├── PageStack.spec           # PyInstaller (--onedir) spec
├── README.md
└── requirements.txt
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python -m app.main
```

## Run Tests

```bash
pytest -v
```

## Build & Release (Windows)

### Prerequisites
- Python 3.10+ (for building only — end users do not need Python)
- [PyInstaller](https://pyinstaller.org/) (`pip install pyinstaller`)
- [Inno Setup 7](https://jrsoftware.org/isdl.php) (to build the Windows installer)

> **Note on Office Conversion:** Image-to-PDF and PDF Merging work 100% standalone. Converting `.ppt`/`.pptx` and `.doc`/`.docx` files requires **Microsoft Office** or **LibreOffice** on the target Windows machine (neither is bundled in the installer).

### 1. Build Standalone App (`--onedir`)

```powershell
.\.venv\Scripts\pyinstaller.exe --clean --noconfirm PageStack.spec
```

This outputs the standalone application folder at `dist\PageStack\PageStack.exe`.

### 2. Build Windows Installer (`PageStack_Setup.exe`)

Compile `installer.iss` using Inno Setup (`ISCC.exe` or Inno Setup Compiler UI):

```powershell
"C:\Program Files (x86)\Inno Setup 7\ISCC.exe" installer.iss
```

This generates `installer\PageStack_Setup.exe` with:
- Custom installation directory selection
- Start Menu and optional Desktop shortcuts
- Application icon and standard Windows uninstaller
- User settings stored in `%LOCALAPPDATA%\PageStack\settings.json` and default PDFs saved to `~/Downloads/PageStack`
