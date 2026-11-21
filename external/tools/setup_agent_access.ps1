<#
.SYNOPSIS
    1-Click Installer & Hardener for Bitwarden Agent Access (aac) and Bitwarden CLI (bw)
.DESCRIPTION
    Downloads the official pinned Windows x86_64 binaries:
      - Bitwarden Agent Access CLI (aac v0.11.0)
      - Standalone Bitwarden CLI (bw cli-v2026.11.0)
    Verifies SHA-256 checksums before extraction, extracts into <Drive>:\tools\agent-access\,
    hardens <HOME>\.access-protocol ACLs to current user only, and ensures
    <Drive>:\tools\agent-access is in User PATH.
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

$InstallDir = "$Drive\tools\agent-access"
$AacExe = Join-Path $InstallDir "aac.exe"
$BwExe = Join-Path $InstallDir "bw.exe"

$AacVersion = "v0.11.0"
$AacUrl = "https://github.com/bitwarden/agent-access/releases/download/v0.11.0/aac-windows-x86_64.zip"
$AacSha256 = "bc72b7e3e04d0cb53d4b1117326045383974f5092588a9bff6e2484029be040c"

$BwVersion = "cli-v2026.11.0"
$BwUrl = "https://github.com/bitwarden/clients/releases/download/cli-v2026.11.0/bw-bit-windows-2026.11.0.zip"
$BwSha256 = "44a22b3f81cbb595c2d591d942be73ecbc5252d9a80471906c60823ac00f9abf"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Setting up Bitwarden Agent Access & CLI on Drive $Drive\ " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null

function Install-PinnedZipBinary {
    param(
        [string]$Name,
        [string]$ExePath,
        [string]$ExeName,
        [string]$Url,
        [string]$ExpectedSha256,
        [string]$ZipName
    )

    if (Test-Path $ExePath) {
        Write-Host "  [i] $ExeName already exists at $ExePath" -ForegroundColor Green
        return
    }

    $TempZip = Join-Path $env:TEMP $ZipName
    $TempExtract = Join-Path $env:TEMP ("extract_" + [IO.Path]::GetFileNameWithoutExtension($ZipName))

    try {
        if (Test-Path $TempZip) { Remove-Item $TempZip -Force }
        if (Test-Path $TempExtract) { Remove-Item $TempExtract -Recurse -Force }

        Write-Host "  [*] Downloading $Name from $Url ..." -ForegroundColor Yellow
        & curl.exe -fL "$Url" -o "$TempZip"
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $TempZip)) {
            throw "Failed to download $Name from $Url"
        }

        $ActualSha256 = (Get-FileHash -Path $TempZip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($ActualSha256 -ne $ExpectedSha256.ToLowerInvariant()) {
            Remove-Item $TempZip -Force -ErrorAction SilentlyContinue
            throw "SHA-256 mismatch for ${ZipName}! Expected: $ExpectedSha256, Actual: $ActualSha256"
        }
        Write-Host "  [+] Verified SHA-256 for $ZipName ($ActualSha256)" -ForegroundColor Green

        Write-Host "  [*] Extracting $ExeName into $InstallDir ..." -ForegroundColor Yellow
        Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force

        $FoundExe = Get-ChildItem -Path $TempExtract -Filter $ExeName -Recurse -File | Select-Object -First 1
        if (-not $FoundExe) {
            throw "$ExeName not found inside $ZipName"
        }
        Copy-Item -Path $FoundExe.FullName -Destination $ExePath -Force
        Write-Host "  [+] Installed $Name at: $ExePath" -ForegroundColor Green
    }
    finally {
        Remove-Item $TempZip -Force -ErrorAction SilentlyContinue
        Remove-Item $TempExtract -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Install-PinnedZipBinary -Name "aac $AacVersion" -ExePath $AacExe -ExeName "aac.exe" -Url $AacUrl -ExpectedSha256 $AacSha256 -ZipName "aac-windows-x86_64.zip"
Install-PinnedZipBinary -Name "bw $BwVersion" -ExePath $BwExe -ExeName "bw.exe" -Url $BwUrl -ExpectedSha256 $BwSha256 -ZipName "bw-bit-windows-2026.11.0.zip"

# Pre-create ~/.access-protocol and restrict Windows ACL to current user only
$ApDir = Join-Path $HOME ".access-protocol"
if (-not (Test-Path $ApDir)) {
    New-Item -ItemType Directory -Path $ApDir -Force | Out-Null
}
& icacls.exe "$ApDir" /inheritance:r /grant:r "${env:USERDOMAIN}\${env:USERNAME}:(OI)(CI)F" | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Warning "icacls returned exit code $LASTEXITCODE for $ApDir"
} else {
    Write-Host "  [+] Hardened ACL on $ApDir for $env:USERNAME only" -ForegroundColor Green
}

# Ensure <Drive>:\tools\agent-access is in User PATH (direct binary dir; no bw.cmd shim)
$UserPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
if (-not $UserPath) { $UserPath = "" }
$PathEntries = $UserPath -split ";" | Where-Object { $_ -ne "" }
if ($PathEntries -notcontains $InstallDir) {
    $PathEntries += $InstallDir
    [System.Environment]::SetEnvironmentVariable("Path", ($PathEntries -join ";"), "User")
    $env:Path = "$env:Path;$InstallDir"
    Write-Host "  [+] Added $InstallDir to User PATH" -ForegroundColor Green
} else {
    Write-Host "  [i] $InstallDir is already in User PATH" -ForegroundColor Green
}

Write-Host "  [*] Installed versions:" -ForegroundColor Yellow
& "$AacExe" --version
& "$BwExe" --version
