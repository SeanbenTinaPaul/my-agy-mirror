<#
.SYNOPSIS
    Bootstrap and install OmniGet portable binaries for the active rig.
.DESCRIPTION
    Downloads the prebuilt portable GUI binary and CLI from GitHub Releases
    into <Drive>:\tools\omniget\ and ensures portable.txt is active so all caches,
    engines, and databases remain confined to secondary drive storage.
#>
param(
    [string]$TargetDrive = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($TargetDrive)) {
    if (Test-Path "E:\") { $TargetDrive = "E:" }
    elseif (Test-Path "D:\") { $TargetDrive = "D:" }
    else { $TargetDrive = "E:" }
}
if (-not $TargetDrive.EndsWith(":")) { $TargetDrive = "${TargetDrive}:" }

$DestDir = "$TargetDrive\tools\omniget"
if (-not (Test-Path $DestDir)) {
    New-Item -ItemType Directory -Path $DestDir -Force | Out-Null
}

# 1. Ensure portable.txt is active before any launch
$PortableMarker = Join-Path $DestDir "portable.txt"
if (-not (Test-Path $PortableMarker)) {
    New-Item -ItemType File -Path $PortableMarker -Force | Out-Null
}

$Version = "0.15.0"
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Installing OmniGet v$Version Portable to $DestDir" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 2. Download and unpack omniget-cli
$CliExe = Join-Path $DestDir "omniget-cli.exe"
if (-not (Test-Path $CliExe)) {
    $CliZip = Join-Path $DestDir "omniget-cli.zip"
    $CliUrl = "https://github.com/OpenSelena/omniget/releases/download/v$Version/omniget-cli-$Version-x86_64-pc-windows-msvc.zip"
    Write-Host "[*] Downloading omniget-cli ($CliUrl) ..." -ForegroundColor Yellow
    curl.exe -fL $CliUrl -o $CliZip
    Expand-Archive -Path $CliZip -DestinationPath $DestDir -Force
    Remove-Item -Path $CliZip -Force
    Write-Host "  [+] Extracted omniget-cli.exe" -ForegroundColor Green
} else {
    Write-Host "  [=] omniget-cli.exe already present." -ForegroundColor Gray
}

# 3. Download portable GUI executable
$GuiExe = Join-Path $DestDir "omniget.exe"
if (-not (Test-Path $GuiExe)) {
    $GuiUrl = "https://github.com/OpenSelena/omniget/releases/download/v$Version/omniget_${Version}_x64-portable.exe"
    Write-Host "[*] Downloading portable GUI binary (~100 MB) ..." -ForegroundColor Yellow
    curl.exe -fL $GuiUrl -o $GuiExe
    Write-Host "  [+] Downloaded omniget.exe" -ForegroundColor Green
} else {
    Write-Host "  [=] omniget.exe already present." -ForegroundColor Gray
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  OmniGet setup completed in $DestDir" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Cyan
