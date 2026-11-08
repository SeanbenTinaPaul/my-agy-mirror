# Setup Herdr Suite (TUI v0.9.5 + Core v0.1.18 + App v0.1.13) on Drive E:
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

Write-Host "=========================================="
Write-Host "   Setting up Herdr Suite on Drive E:     "
Write-Host "=========================================="

$toolsRoot = "E:\tools"
$tuiBinDir = Join-Path $toolsRoot "herdr\bin"
$tuiHomeDir = Join-Path $toolsRoot "herdr\home"
$coreDir = Join-Path $toolsRoot "herdr-core"
$appDir = Join-Path $toolsRoot "herdr-app"

# Ensure directories exist
New-Item -ItemType Directory -Force -Path $tuiBinDir | Out-Null
New-Item -ItemType Directory -Force -Path $tuiHomeDir | Out-Null
New-Item -ItemType Directory -Force -Path $coreDir | Out-Null
New-Item -ItemType Directory -Force -Path $appDir | Out-Null

# ----------------------------------------------------
# 1. Install Herdr TUI (v0.9.5)
# ----------------------------------------------------
Write-Host "`n[1/3] Installing Herdr TUI into $tuiBinDir..."
[Environment]::SetEnvironmentVariable("HERDR_HOME", $tuiHomeDir, "User")
$env:HERDR_HOME = $tuiHomeDir
$env:HERDR_INSTALL_DIR = $tuiBinDir

try {
    $tuiInstallerScript = Join-Path $env:TEMP "herdr_tui_install.ps1"
    curl.exe -fsSL "https://herdr.dev/install.ps1" -o $tuiInstallerScript
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $tuiInstallerScript -InstallDir $tuiBinDir
} catch {
    Write-Warning "TUI direct script failed, falling back to direct package extraction: $_"
    $zipUrl = "https://github.com/herdrdev/herdr/releases/download/v0.9.5/herdr-windows-x86_64.zip"
    $tmpZip = Join-Path $env:TEMP "herdr-tui.zip"
    curl.exe -fsSL $zipUrl -o $tmpZip
    Expand-Archive -LiteralPath $tmpZip -DestinationPath $tuiBinDir -Force
    Remove-Item -Force $tmpZip -ErrorAction SilentlyContinue
}

# ----------------------------------------------------
# 2. Install Herdr Core (hc v0.1.18)
# ----------------------------------------------------
Write-Host "`n[2/3] Installing Herdr Core (hc) into $coreDir..."
$env:HC_INSTALL_DIR = $coreDir
try {
    $coreInstallerScript = Join-Path $env:TEMP "herdr_core_install.ps1"
    curl.exe -fsSL "https://releases.herdr.dev/core/install.ps1" -o $coreInstallerScript
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $coreInstallerScript
} catch {
    Write-Warning "Core installer script failed, falling back to direct extraction: $_"
    $coreZip = "https://releases.herdr.dev/core/0.1.18/herdr-core-windows-x86_64.zip"
    $tmpCoreZip = Join-Path $env:TEMP "herdr-core.zip"
    curl.exe -fsSL $coreZip -o $tmpCoreZip
    $tar = Join-Path $env:SystemRoot "System32\tar.exe"
    & $tar -xf $tmpCoreZip -C $coreDir
    Remove-Item -Force $tmpCoreZip -ErrorAction SilentlyContinue
}

# ----------------------------------------------------
# 3. Install Herdr Desktop App (v0.1.13)
# ----------------------------------------------------
Write-Host "`n[3/3] Installing Herdr Desktop App into $appDir..."
$appUrl = "https://releases.herdr.dev/app/0.1.13/herdr-app-windows-x86_64.tar.gz"
$appTmp = Join-Path $env:TEMP "herdr-app.tar.gz"
curl.exe -fsSL $appUrl -o $appTmp

$tar = Join-Path $env:SystemRoot "System32\tar.exe"
$appExtractTmp = Join-Path $env:TEMP "herdr-app-extract-$PID"
New-Item -ItemType Directory -Force -Path $appExtractTmp | Out-Null
& $tar -xzf $appTmp -C $appExtractTmp

if (Test-Path "$appExtractTmp\herdr-app") {
    Copy-Item -Recurse -Force "$appExtractTmp\herdr-app\*" $appDir
} else {
    Copy-Item -Recurse -Force "$appExtractTmp\*" $appDir
}
Remove-Item -Recurse -Force $appExtractTmp, $appTmp -ErrorAction SilentlyContinue

# Create Start Menu shortcut
$menuDir = [Environment]::GetFolderPath("Programs")
$menuLnk = Join-Path $menuDir "Herdr.lnk"
$wshell = New-Object -ComObject WScript.Shell
$shortcut = $wshell.CreateShortcut($menuLnk)
$shortcut.TargetPath = Join-Path $appDir "herdr-app.exe"
$shortcut.WorkingDirectory = $env:USERPROFILE
$shortcut.Description = "Herdr Desktop App - Agent-native multi-terminal"
$shortcut.Save()

# ----------------------------------------------------
# 4. Create compatibility junctions in %LOCALAPPDATA%\Programs
# ----------------------------------------------------
Write-Host "`nCreating local junctions to preserve Drive C: space..."
$localPrograms = Join-Path $env:LOCALAPPDATA "Programs"
New-Item -ItemType Directory -Force -Path $localPrograms | Out-Null

$appJunction = Join-Path $localPrograms "herdr-app"
if (-not (Test-Path $appJunction)) {
    New-Item -ItemType Junction -Path $appJunction -Target $appDir | Out-Null
}

$coreJunction = Join-Path $localPrograms "herdr-core"
if (-not (Test-Path $coreJunction)) {
    New-Item -ItemType Junction -Path $coreJunction -Target $coreDir | Out-Null
}

$tuiJunction = Join-Path $localPrograms "Herdr"
if (-not (Test-Path $tuiJunction)) {
    New-Item -ItemType Junction -Path $tuiJunction -Target (Join-Path $toolsRoot "herdr") | Out-Null
}

# ----------------------------------------------------
# 5. Configure User PATH
# ----------------------------------------------------
Write-Host "`nUpdating User PATH..."
$userKey = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
$userPath = [string]$userKey.GetValue("Path", "", [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
$pathParts = $userPath -split ";" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

$pathsToAdd = @($tuiBinDir, $coreDir, $appDir)
$modified = $false
foreach ($p in $pathsToAdd) {
    if ($pathParts -notcontains $p) {
        $pathParts = @($p) + $pathParts
        $modified = $true
    }
}

if ($modified) {
    $newUserPath = ($pathParts -join ";")
    $kind = if ($userKey.GetValueNames() -contains "Path") { $userKey.GetValueKind("Path") } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
    $userKey.SetValue("Path", $newUserPath, $kind)
    Write-Host "User PATH updated successfully."
} else {
    Write-Host "Target paths already present in User PATH."
}
$userKey.Close()

# Broadcast environment change
[Environment]::SetEnvironmentVariable("HERDR_INSTALLING", "1", "User")
[Environment]::SetEnvironmentVariable("HERDR_INSTALLING", $null, "User")

Write-Host "`n=========================================="
Write-Host "   Herdr Suite Setup Completed!           "
Write-Host "=========================================="
