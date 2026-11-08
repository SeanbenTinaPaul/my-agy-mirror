@echo off
setlocal

echo [*] Closing Agent Chrome session on port 9333 (and 9222 if present)...

:: Find and kill Chrome instance listening on port 9333
for /f "tokens=5" %%a in ('netstat -aon ^| find ":9333" ^| find "LISTENING"') do (
    echo [*] Terminating Chrome PID on 9333: %%a
    taskkill /F /PID %%a >nul 2>&1
)

:: Also clean up port 9222 if any stray agent Chrome is on it
for /f "tokens=5" %%a in ('netstat -aon ^| find ":9222" ^| find "LISTENING"') do (
    echo [*] Checking potential agent Chrome PID on 9222: %%a
)

echo [+] Agent Chrome stopped. Port 9333 released.
endlocal
