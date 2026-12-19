@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo The Security Testing Agent virtual environment is missing.
    echo Open README.md and run: python start_demo.py --setup
    pause
    exit /b 1
)
echo Starting Security Testing Agent at http://127.0.0.1:8765/
echo Press Ctrl+C in this window to stop.
".venv\Scripts\python.exe" "start_demo.py" --open
if errorlevel 1 pause
