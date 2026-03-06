@echo off
setlocal EnableExtensions

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    echo Install Python and enable "Add Python to PATH", then run this file again.
    pause
    exit /b 1
)

if not exist .venv (
    echo [INFO] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 goto :fail
)

echo [INFO] Activating virtual environment...
call .venv\Scripts\activate
if errorlevel 1 goto :fail

echo [INFO] Upgrading pip...
python -m pip install --upgrade pip
if errorlevel 1 goto :fail

echo [INFO] Installing dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo [INFO] Building EXE...
python -m PyInstaller --noconfirm --clean --windowed --onefile --name "EestAudioConverter" ^
  --icon assets\eest_audio_converter.ico ^
  app.py
if errorlevel 1 goto :fail

echo.
echo [SUCCESS] Build finished. EXE is in dist\EestAudioConverter.exe
pause
exit /b 0

:fail
echo.
echo [ERROR] Build failed. Scroll up to the first error message above.
pause
exit /b 1
