@echo off
setlocal EnableExtensions EnableDelayedExpansion

rem ============================================================================
rem  PageStack One-Click Windows Build Script
rem  Outputs all release artifacts to F:\mydesktopapplication\
rem ============================================================================

cd /d "%~dp0"
set "PROJECT_ROOT=%CD%"
set "OUT_ROOT=F:\mydesktopapplication"
set "PORTABLE_DIR=%OUT_ROOT%\PageStack_Portable"
set "LOG_DIR=%OUT_ROOT%\build_logs"
set "LOG_FILE=%LOG_DIR%\latest_build.log"
set "RELEASE_INFO=%OUT_ROOT%\release_info.txt"
set "NO_PAUSE=0"

if /I "%~1"=="--no-pause" set "NO_PAUSE=1"
if "%PAGESTACK_NO_PAUSE%"=="1" set "NO_PAUSE=1"

echo ============================================================================
echo  PageStack Automated Windows Build
echo ============================================================================
echo Project Root : %PROJECT_ROOT%
echo Output Folder: %OUT_ROOT%
echo.

rem --- Step 1: Verify F: drive and output directories ---
if not exist "F:\" (
    echo [ERROR] Drive F:\ is not available or not mounted.
    echo Please connect or mount drive F:\ and run build.bat again.
    goto :fail_no_log
)

if not exist "%OUT_ROOT%" mkdir "%OUT_ROOT%" >nul 2>&1
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Cannot create output directory "%LOG_DIR%".
    echo Check write permissions on F:\.
    goto :fail_no_log
)

rem Initialize fresh build log
(
    echo ============================================================================
    echo PageStack Build Log - %DATE% %TIME%
    echo Project Root: %PROJECT_ROOT%
    echo ============================================================================
) > "%LOG_FILE%"

call :log "[1/8] Output directories verified: %OUT_ROOT%"

rem --- Step 2: Detect Python ---
set "PYTHON_EXE="
if exist "%PROJECT_ROOT%\.venv\Scripts\python.exe" (
    set "PYTHON_EXE=%PROJECT_ROOT%\.venv\Scripts\python.exe"
) else (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    )
)

if not defined PYTHON_EXE (
    call :log "[ERROR] Python was not found in .venv or on PATH."
    call :log "Please install Python 3.10+ or create .venv first."
    goto :fail
)
call :log "[2/8] Using Python: %PYTHON_EXE%"

rem --- Step 3: Read APP_NAME, APP_VERSION, and Python version from app/config.py ---
set "META_BAT=%TEMP%\pagestack_meta_%RANDOM%.bat"
"%PYTHON_EXE%" -c "import sys; from app.config import APP_NAME, APP_VERSION; print(f'set \"APP_NAME={APP_NAME}\"'); print(f'set \"APP_VERSION={APP_VERSION}\"'); print(f'set \"PY_VERSION={sys.version.split()[0]}\"')" > "%META_BAT%" 2>> "%LOG_FILE%"
if errorlevel 1 (
    if exist "%META_BAT%" del /q "%META_BAT%" >nul 2>&1
    call :log "[ERROR] Failed to read APP_NAME / APP_VERSION from app/config.py."
    goto :fail
)
call "%META_BAT%"
del /q "%META_BAT%" >nul 2>&1

if not defined APP_VERSION (
    call :log "[ERROR] Failed to read APP_NAME / APP_VERSION from app/config.py."
    goto :fail
)
call :log "[3/8] Detected %APP_NAME% v%APP_VERSION% (Python %PY_VERSION%)"

rem --- Step 4: Check and install build & runtime dependencies ---
if not exist "%PROJECT_ROOT%\requirements.txt" (
    call :log "[ERROR] requirements.txt not found in %PROJECT_ROOT%."
    goto :fail
)

"%PYTHON_EXE%" -c "import customtkinter, PIL, pypdf, pymupdf, win32com.client, pytest, PyInstaller" >nul 2>&1
if errorlevel 1 (
    call :log "[4/8] Installing missing dependencies from requirements.txt and PyInstaller..."
    "%PYTHON_EXE%" -m pip install -r "%PROJECT_ROOT%\requirements.txt" pyinstaller >> "%LOG_FILE%" 2>&1
    if errorlevel 1 (
        call :log "[ERROR] Failed to install required Python packages. See %LOG_FILE%."
        goto :fail
    )
) else (
    call :log "[4/8] All required Python dependencies and PyInstaller are installed."
)

rem --- Step 5: Detect Inno Setup Compiler (ISCC.exe) ---
set "ISCC_EXE="
for %%I in (
    "C:\Program Files (x86)\Inno Setup 7\ISCC.exe"
    "C:\Program Files\Inno Setup 7\ISCC.exe"
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    "C:\Program Files\Inno Setup 6\ISCC.exe"
) do (
    if not defined ISCC_EXE if exist %%I set "ISCC_EXE=%%~I"
)
if not defined ISCC_EXE (
    for /f "delims=" %%I in ('where iscc 2^>nul') do (
        if not defined ISCC_EXE set "ISCC_EXE=%%I"
    )
)
if not defined ISCC_EXE (
    call :log "[ERROR] Inno Setup Compiler (ISCC.exe) was not found."
    call :log "Please install Inno Setup 7 from: https://jrsoftware.org/isdl.php"
    goto :fail
)
call :log "[5/8] Found Inno Setup: %ISCC_EXE%"

rem --- Step 6: Run pytest suite ---
call :log "[6/8] Running pytest test suite..."
"%PYTHON_EXE%" -m pytest -v >> "%LOG_FILE%" 2>&1
if errorlevel 1 (
    call :log "[ERROR] Tests failed! Release build aborted. Check %LOG_FILE% for details."
    goto :fail
)
call :log "      All tests passed."

rem --- Step 7: Clean temporary build folders and run PyInstaller ---
call :log "[7/8] Cleaning temporary build artifacts and building with PyInstaller..."
if exist "%PROJECT_ROOT%\build" rmdir /s /q "%PROJECT_ROOT%\build"
if exist "%PROJECT_ROOT%\dist" rmdir /s /q "%PROJECT_ROOT%\dist"
if exist "%PROJECT_ROOT%\installer" rmdir /s /q "%PROJECT_ROOT%\installer"

if not exist "%PROJECT_ROOT%\PageStack.spec" (
    call :log "[ERROR] PageStack.spec not found."
    goto :fail
)
if not exist "%PROJECT_ROOT%\assets\app.ico" (
    call :log "[ERROR] assets\app.ico not found."
    goto :fail
)

"%PYTHON_EXE%" -m PyInstaller --clean --noconfirm "%PROJECT_ROOT%\PageStack.spec" >> "%LOG_FILE%" 2>&1
if errorlevel 1 (
    call :log "[ERROR] PyInstaller build failed. Check %LOG_FILE% for details."
    goto :fail
)
if not exist "%PROJECT_ROOT%\dist\PageStack\PageStack.exe" (
    call :log "[ERROR] Expected executable dist\PageStack\PageStack.exe was not created."
    goto :fail
)

rem Stage portable build to F:\mydesktopapplication\PageStack_Portable\
if exist "%PORTABLE_DIR%" rmdir /s /q "%PORTABLE_DIR%"
mkdir "%PORTABLE_DIR%" >nul 2>&1
robocopy "%PROJECT_ROOT%\dist\PageStack" "%PORTABLE_DIR%" /E /NFL /NDL /NJH /NJS /NC /NS >> "%LOG_FILE%" 2>&1
if errorlevel 8 (
    call :log "[ERROR] Failed to copy portable files to %PORTABLE_DIR%."
    goto :fail
)
if not exist "%PORTABLE_DIR%\PageStack.exe" (
    call :log "[ERROR] Portable executable missing at %PORTABLE_DIR%\PageStack.exe."
    goto :fail
)
call :log "      Portable app ready: %PORTABLE_DIR%\PageStack.exe"

rem --- Step 8: Build Inno Setup Installer directly to F:\mydesktopapplication\ ---
call :log "[8/8] Compiling Windows Installer with Inno Setup..."
"%ISCC_EXE%" /DMyAppName="%APP_NAME%" /DMyAppVersion="%APP_VERSION%" /O"%OUT_ROOT%" "%PROJECT_ROOT%\installer.iss" >> "%LOG_FILE%" 2>&1
if errorlevel 1 (
    call :log "[ERROR] Inno Setup compilation failed. Check %LOG_FILE% for details."
    goto :fail
)
if not exist "%OUT_ROOT%\PageStack_Setup.exe" (
    call :log "[ERROR] Installer missing at %OUT_ROOT%\PageStack_Setup.exe."
    goto :fail
)

rem Clean temporary build/dist directories in project root
if exist "%PROJECT_ROOT%\build" rmdir /s /q "%PROJECT_ROOT%\build"
if exist "%PROJECT_ROOT%\dist" rmdir /s /q "%PROJECT_ROOT%\dist"

rem Generate release_info.txt
for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "Get-Date -Format 'yyyy-MM-dd HH:mm:ss'"`) do set "BUILD_TIMESTAMP=%%T"
(
    echo Application Name    : %APP_NAME%
    echo Application Version : %APP_VERSION%
    echo Build Date and Time : %BUILD_TIMESTAMP%
    echo Python Version      : %PY_VERSION%
    echo Build Status        : SUCCESS
    echo.
    echo Portable Executable : %PORTABLE_DIR%\PageStack.exe
    echo Windows Installer   : %OUT_ROOT%\PageStack_Setup.exe
    echo Build Log           : %LOG_FILE%
) > "%RELEASE_INFO%"

call :log ""
call :log "============================================================================"
call :log " BUILD SUCCEEDED - %APP_NAME% v%APP_VERSION%"
call :log " Installer : %OUT_ROOT%\PageStack_Setup.exe"
call :log " Portable  : %PORTABLE_DIR%\PageStack.exe"
call :log " Release   : %RELEASE_INFO%"
call :log " Log       : %LOG_FILE%"
call :log "============================================================================"

if "%NO_PAUSE%"=="0" pause
exit /b 0

:log
echo %~1
echo %~1 >> "%LOG_FILE%"
exit /b 0

:fail
echo.
echo ============================================================================
echo  BUILD FAILED - Check log: %LOG_FILE%
echo ============================================================================
if "%NO_PAUSE%"=="0" pause
exit /b 1

:fail_no_log
echo.
echo ============================================================================
echo  BUILD FAILED
echo ============================================================================
if "%NO_PAUSE%"=="0" pause
exit /b 1
