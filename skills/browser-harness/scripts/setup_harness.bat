@echo off
setlocal

echo ========================================================
echo   Browser-Harness Setup & Privacy Hardening
echo ========================================================

echo [*] Installing browser-harness package...
where uv >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [*] Detected uv. Installing via uv tool...
    uv tool install --python 3.12 --upgrade browser-harness
) else (
    echo [*] Installing via pip...
    python -m pip install --upgrade browser-harness
)

echo [*] Disabling PostHog telemetry phone-home...
setx ANONYMIZED_TELEMETRY "false" >nul 2>&1
set "ANONYMIZED_TELEMETRY=false"

where browser-harness >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [*] Running telemetry and recordings disable commands...
    browser-harness telemetry disable
    browser-harness recordings disable
)

echo.
echo [+] Setup complete!
echo [+] Telemetry disabled: ANONYMIZED_TELEMETRY=false
echo [+] Recordings disabled to protect disk privacy.
echo ========================================================
endlocal
