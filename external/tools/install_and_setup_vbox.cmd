@echo off
setlocal
cd /d "%~dp0"

:: Check for Administrative privileges
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Administrative permissions required.
    echo [*] Requesting elevation...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

title VirtualBox USB Forensics Rig - Automated Setup
cls
echo ========================================================================
echo   VirtualBox 7.2.22 & USB Forensics Rig Setup
echo ========================================================================
echo.

set "INSTALLER=E:\Download_installers\VirtualBox-7.2.22-175245-Win.exe"
set "EXTPACK=E:\Download_installers\Oracle_VirtualBox_Extension_Pack-7.2.22.vbox-extpack"

if not exist "%INSTALLER%" (
    echo [ERROR] VirtualBox installer not found at %INSTALLER%
    pause
    exit /b 1
)

set "TARGET_DIR=E:\tools\VirtualBox"

echo [*] Installing VirtualBox 7.2.22 silently to %TARGET_DIR%...
echo     (Preserves C: drive space per disk storage guidelines)
"%INSTALLER%" --silent --ignore-reboot --msiparams INSTALLDIR="%TARGET_DIR%" ALLUSERS=1
if %errorlevel% neq 0 (
    echo [!] Silent install to E:\ returned code %errorlevel%. Trying default installation...
    "%INSTALLER%" --silent --ignore-reboot --msiparams ALLUSERS=1
    if %errorlevel% neq 0 (
        echo [!] Running standard interactive installer...
        start /wait "" "%INSTALLER%"
    )
)

echo [*] Applying hardened VM configuration and Extension Pack...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_vbox_usb_vm.ps1"

echo.
echo ========================================================================
echo  Setup Completed!
echo  To start your isolated USB Forensics machine:
echo    "E:\tools\VirtualBox\VirtualBox.exe" --startvm "USB-Forensics-Airgap"
echo  (Or launch Oracle VM VirtualBox from your Start Menu)
echo ========================================================================
echo.
pause
