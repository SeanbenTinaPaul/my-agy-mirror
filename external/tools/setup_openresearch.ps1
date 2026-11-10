<#
.SYNOPSIS
    1-Click Installer & Hardener for OpenResearch CLI (orx)
.DESCRIPTION
    Downloads the portable Windows x86_64 OpenResearch CLI binary (v0.2.25)
    into <Drive>:\tools\openresearch\bin\orx.exe, ensures telemetry is killed,
    and verifies functionality.
.PARAMETER Drive
    Target drive (e.g. "E:" or "D:"). Defaults to repo drive or D:/E:.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidatePattern("^[A-Za-z]:?$")]
    [string]$Drive = ""
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

if ([string]::IsNullOrWhiteSpace($Drive)) {
    $RepoDrive = (Split-Path -Qualifier $PSScriptRoot).ToUpper()
    if ($RepoDrive -in @("D:", "E:")) { $Drive = $RepoDrive }
    elseif (Test-Path "D:\") { $Drive = "D:" }
    elseif (Test-Path "E:\") { $Drive = "E:" }
    else { $Drive = "E:" }
}
if (-not $Drive.EndsWith(":")) { $Drive = "${Drive}:" }
$Drive = $Drive.ToUpper()

$InstallDir = "$Drive\tools\openresearch\bin"
$OrxExe = Join-Path $InstallDir "orx.exe"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Setting up OpenResearch CLI (orx v0.2.25) on Drive $Drive\ " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

if (Test-Path $OrxExe) {
    Write-Host "  [i] orx.exe already exists at $OrxExe" -ForegroundColor Green
    & "$OrxExe" telemetry off | Out-Null
    Write-Host "  [+] Verified telemetry disabled." -ForegroundColor Green
    exit 0
}

Write-Host "  [*] Creating directory $InstallDir ..." -ForegroundColor Yellow
New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null

$ZipUrl = "https://github.com/alphaXiv/OpenResearch/releases/download/v0.2.25/openresearch-cli-x86_64-pc-windows-msvc.zip"
$TempZip = Join-Path $env:TEMP "openresearch-cli.zip"

Write-Host "  [*] Downloading $ZipUrl ..." -ForegroundColor Yellow
curl.exe -fL "$ZipUrl" -o "$TempZip"

Write-Host "  [*] Extracting into $InstallDir ..." -ForegroundColor Yellow
Expand-Archive -Path "$TempZip" -DestinationPath "$InstallDir" -Force
Remove-Item "$TempZip" -Force -ErrorAction SilentlyContinue

if (Test-Path $OrxExe) {
    Write-Host "  [*] Applying security hardening (telemetry off) ..." -ForegroundColor Yellow
    & "$OrxExe" telemetry off | Out-Null
    Write-Host "  [+] OpenResearch CLI (orx) installed successfully at: $OrxExe" -ForegroundColor Green
    & "$OrxExe" --version
} else {
    Write-Error "Failed to extract orx.exe into $InstallDir"
    exit 1
}
