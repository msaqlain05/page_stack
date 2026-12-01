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
│   │   ├── converter.py     # PPT/PPTX to PDF conversion logic
│   │   └── validator.py     # Input/output validation helpers
│   └── ui/
│       ├── __init__.py
│       ├── components.py    # Reusable UI widgets
│       └── main_window.py   # Main application window
├── assets/                  # Icons, images, and UI assets
├── tests/
│   ├── __init__.py
│   └── test_converter.py    # Unit tests
├── .gitignore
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
