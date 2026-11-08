@echo off
setlocal

set "VENV_PYTHON=E:\tools\browser-use\.venv\Scripts\python.exe"
set "SCRIPT_PATH=C:\Users\USER\.gemini\config\skills\browser-harness\scripts\run_vision_fallback.py"

if not exist "%VENV_PYTHON%" (
    echo [!] Error: Dedicated browser-use venv not found at: %VENV_PYTHON%
    exit /b 1
)

"%VENV_PYTHON%" "%SCRIPT_PATH%" %*
endlocal
