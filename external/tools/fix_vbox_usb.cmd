@echo off
setlocal
cd /d "%~dp0"

:: Check for Administrative privileges
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Administrative permissions required to register kernel drivers.
    echo [*] Requesting elevation...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

title VirtualBox Host USB Proxy Repair
cls
echo ========================================================================
echo   VirtualBox Host USB Proxy Service & Driver Repair
echo ========================================================================
echo.

set "VBOX_DIR=C:\Program Files\Oracle\VirtualBox"

if not exist "%VBOX_DIR%\drivers\USB\filter\VBoxUSBMon.inf" (
    echo [ERROR] Could not find VBoxUSBMon.inf at %VBOX_DIR%\drivers\USB\filter\
    pause
    exit /b 1
)

echo [*] Staging and installing VBoxUSBMon filter driver via PnPUtil...
pnputil /add-driver "%VBOX_DIR%\drivers\USB\filter\VBoxUSBMon.inf" /install

echo [*] Staging and installing VBoxUSB device driver via PnPUtil...
pnputil /add-driver "%VBOX_DIR%\drivers\USB\device\VBoxUSB.inf" /install

echo [*] Installing INF sections via SetupAPI...
rundll32.exe setupapi,InstallHinfSection DefaultInstall 132 "%VBOX_DIR%\drivers\USB\filter\VBoxUSBMon.inf"
rundll32.exe setupapi,InstallHinfSection DefaultInstall 132 "%VBOX_DIR%\drivers\USB\device\VBoxUSB.inf"

echo [*] Ensuring driver files are in System32\drivers...
if not exist "%SystemRoot%\System32\drivers\VBoxUSBMon.sys" (
    copy /y "%VBOX_DIR%\drivers\USB\filter\VBoxUSBMon.sys" "%SystemRoot%\System32\drivers\"
)
if not exist "%SystemRoot%\System32\drivers\VBoxUSB.sys" (
    copy /y "%VBOX_DIR%\drivers\USB\device\VBoxUSB.sys" "%SystemRoot%\System32\drivers\"
)

echo [*] Registering VBoxUSBMon service if needed...
sc query VBoxUSBMon >nul 2>&1
if %errorlevel% neq 0 (
    sc create VBoxUSBMon type= kernel start= auto binPath= "%SystemRoot%\System32\drivers\VBoxUSBMon.sys" displayName= "VirtualBox USB Monitor Service"
)

echo [*] Starting VBoxUSBMon service...
net start VBoxUSBMon

echo [*] Refreshing VirtualBox services...
net stop VBoxSDS >nul 2>&1
net start VBoxSDS >nul 2>&1

echo.
echo [*] Checking Service Status:
sc query VBoxUSBMon

echo.
echo ========================================================================
echo  Repair completed!
echo  Next steps:
echo   1. Close the Oracle VM VirtualBox window completely.
echo   2. Re-open Oracle VM VirtualBox.
echo   3. Start the "USB-Forensics-Airgap" VM.
echo  (If Windows still requires it, a host PC reboot will finalize the driver).
echo ========================================================================
echo.
pause
