@echo off
setlocal
set "DIR=%~dp0"
if "%DIR:~-1%"=="\" set "DIR=%DIR:~0,-1%"

set "PY=%DIR%\.venv\Scripts\python.exe"
if not exist "%PY%" (
    python -c "import sys" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo [!] Python virtual environment not found at .venv and python was not in PATH.
    pause
    exit /b 1
)

"%PY%" -X utf8 "%DIR%\scan\zero-breach-toolkit.py" --indicator-cache "%DIR%\indicator_cache" %*
set "RC=%errorlevel%"
endlocal
exit /b %RC%
