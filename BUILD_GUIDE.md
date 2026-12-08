# PageStack Windows Build & Release Guide

## One-Click Build

After making changes to the PageStack codebase, simply double-click **`build.bat`** in the project root (or run `build.bat --no-pause` from a terminal).

### What `build.bat` Does Automatically
1. Verifies that `F:\` is available and creates `F:\mydesktopapplication\`.
2. Detects `.venv\Scripts\python.exe` (or `python` on `PATH`).
3. Reads `APP_NAME` and `APP_VERSION` from `app/config.py`.
4. Checks `requirements.txt` and installs any missing build/runtime packages (including `pyinstaller`).
5. Locates **Inno Setup** (`ISCC.exe`).
6. Runs the `pytest` suite and **aborts the build** if any test fails.
7. Cleans temporary `build/` and `dist/` folders and packages the app with `PageStack.spec` (`--onedir`, no console window, bundled `customtkinter` assets and `assets/app.ico`).
8. Copies the standalone portable build to `F:\mydesktopapplication\PageStack_Portable\`.
9. Compiles `installer.iss` into `F:\mydesktopapplication\PageStack_Setup.exe`.
10. Cleans temporary project `build/` and `dist/` directories and writes `release_info.txt` + `build_logs\latest_build.log`.

---

## Output Structure

All release artifacts are placed exclusively in `F:\mydesktopapplication\`:

```text
F:\mydesktopapplication\
├── PageStack_Setup.exe          # Windows Installer (Start Menu, Desktop shortcut, Uninstaller)
├── PageStack_Portable\
│   ├── PageStack.exe            # Portable executable (runs without Python)
│   └── _internal\               # Bundled Python runtime & dependencies
├── build_logs\
│   └── latest_build.log         # Detailed build & test output
└── release_info.txt             # App name, version, build date, Python version, status
```

---

## Prerequisites (Build Machine Only)

End users **do not** need Python installed. On the build machine, you need:
- **Windows 10 / 11 (64-bit)**
- **Python 3.10+** (or the project `.venv`)
- **Inno Setup 7** (or 6): https://jrsoftware.org/isdl.php
- Drive **`F:\`** mounted and writable

---

## Runtime Notes for End Users

- **Image to PDF** (`Pillow`) and **Merge PDF** (`pypdf`) work **100% standalone** with no external software.
- **PPT/PPTX** and **DOC/DOCX** conversion requires **Microsoft Office** (PowerPoint/Word via `pywin32` COM) or **LibreOffice** installed on the target Windows PC. Neither is bundled; if both are missing, PageStack displays a clear error message.
- User settings (`settings.json`) are stored in `%LOCALAPPDATA%\PageStack\` and preserved across installer upgrades. Default converted PDFs are saved to `~/Downloads/PageStack`.

---

## Updating the Application Version

Update `APP_VERSION` in `app/config.py` (for example, `APP_VERSION = "0.6.0"`), save, and run `build.bat`. Both `release_info.txt` and `PageStack_Setup.exe` will automatically pick up the new version.

---

## Troubleshooting

- **`Drive F:\ is not available`**: Ensure your `F:\` drive is connected/mounted before running `build.bat`.
- **`Inno Setup Compiler (ISCC.exe) was not found`**: Install Inno Setup 7 in its default location (`C:\Program Files (x86)\Inno Setup 7\` or `C:\Program Files\Inno Setup 7\`) or add `ISCC.exe` to `PATH`.
- **`Tests failed!`**: Open `F:\mydesktopapplication\build_logs\latest_build.log` to see which `pytest` test failed, fix it, and re-run `build.bat`.
- **Antivirus false positive on `PageStack.exe`**: Unsigned PyInstaller executables can occasionally trigger Windows Defender heuristics; add an exclusion or sign the binary with a code-signing certificate for public releases.
