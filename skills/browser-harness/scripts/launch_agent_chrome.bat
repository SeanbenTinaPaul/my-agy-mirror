@echo off
setlocal

set "PROFILE_DIR=C:\Users\USER\agent-chrome-profile"
set "CHROME_BIN=C:\Program Files\Google\Chrome\Application\chrome.exe"

if not exist "%PROFILE_DIR%" (
    echo [*] Creating dedicated Agent Chrome profile directory: %PROFILE_DIR%
    mkdir "%PROFILE_DIR%"
)

if not exist "%CHROME_BIN%" (
    if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" (
        set "CHROME_BIN=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ) else if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" (
        set "CHROME_BIN=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
    ) else (
        echo [!] Error: Google Chrome not found at standard locations.
        exit /b 1
    )
)

echo [*] Starting isolated Agent Chrome on dedicated port 9333...
echo [i] This browser is completely isolated from your personal logins and banking.
echo [i] Note: Port 9222 is occupied by Lenovo Vantage on this machine, using port 9333.

start "" "%CHROME_BIN%" ^
  --remote-debugging-port=9333 ^
  --remote-allow-origins=* ^
  --user-data-dir="%PROFILE_DIR%" ^
  --no-first-run ^
  --no-default-browser-check

echo [+] Agent Chrome launched successfully on port 9333.
endlocal
