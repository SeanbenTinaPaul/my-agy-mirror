<#
.SYNOPSIS
    Verified Installer & Hardener for CodeGraph CLI & Local MCP Runtime (v1.6.4)
.DESCRIPTION
    Downloads (or installs from -LocalZip) the official CodeGraph win32-x64 release bundle,
    enforces mandatory fail-closed SHA-256 verification, extracts cleanly onto <Drive>:\tools\codegraph\current,
    creates a hardened CLI shim at <Drive>:\tools\sysinternals\codegraph.cmd, and disables
    telemetry, background update checks, and runtime self-download fallbacks.
.PARAMETER Drive
    Target secondary drive (e.g., "E:" or "D:"). Auto-detects if omitted.
.PARAMETER Version
    Release tag to install (default: "v1.6.4").
.PARAMETER ExpectedSha256
    Expected SHA-256 hex digest for codegraph-win32-x64.zip. Defaults to the verified v1.6.4 hash.
.PARAMETER LocalZip
    Optional path to an already-downloaded codegraph-win32-x64.zip archive.
.PARAMETER Force
    Reinstall even if CodeGraph is already present at <Drive>:\tools\codegraph\current.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidatePattern("^[A-Za-z]:?$")]
    [string]$Drive = "",

    [Parameter(Mandatory = $false)]
    [string]$Version = "v1.6.4",

    [Parameter(Mandatory = $false)]
    [string]$ExpectedSha256 = "44bc9b5a386b535e2eb8970e9ba8e13e0dd931a357b4adfba8147207e680d5da",

    [Parameter(Mandatory = $false)]
    [string]$LocalZip = "",

    [Parameter(Mandatory = $false)]
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

if ([string]::IsNullOrWhiteSpace($Drive)) {
    $ScriptDrive = (Split-Path -Qualifier $PSScriptRoot).ToUpper()
    if ($ScriptDrive -in @("D:", "E:")) { $Drive = $ScriptDrive }
    elseif (Test-Path "D:\") { $Drive = "D:" }
    elseif (Test-Path "E:\") { $Drive = "E:" }
    else { $Drive = "E:" }
}
if (-not $Drive.EndsWith(":")) { $Drive = "${Drive}:" }
$Drive = $Drive.ToUpper()

$DefaultV164Sha = "44bc9b5a386b535e2eb8970e9ba8e13e0dd931a357b4adfba8147207e680d5da"
$TargetVersion = $Version.Trim()
if ($TargetVersion -notmatch "^v") { $TargetVersion = "v$TargetVersion" }

$Repo = "colbymchenry/codegraph"
$AssetName = "codegraph-win32-x64.zip"
$RootDir = "$Drive\tools\codegraph"
$InstallDir = Join-Path $RootDir "current"
$NodeExe = Join-Path $InstallDir "node.exe"
$EntryJs = Join-Path $InstallDir "lib\dist\bin\codegraph.js"
$ShimDir = "$Drive\tools\sysinternals"
$ShimPath = Join-Path $ShimDir "codegraph.cmd"

# Enforce privacy and air-gap defaults in the current process immediately.
$env:CODEGRAPH_TELEMETRY = "0"
$env:CODEGRAPH_NO_UPDATE_CHECK = "1"
$env:CODEGRAPH_NO_DOWNLOAD = "1"

function Write-HardenedShim {
    New-Item -ItemType Directory -Path $ShimDir -Force | Out-Null
    $ShimBody = @(
        "@echo off",
        "setlocal",
        'set "CODEGRAPH_TELEMETRY=0"',
        'set "CODEGRAPH_NO_UPDATE_CHECK=1"',
        'set "CODEGRAPH_NO_DOWNLOAD=1"',
        "`"$NodeExe`" --liftoff-only --disable-warning=ExperimentalWarning --max-semi-space-size=16 `"$EntryJs`" %*",
        "exit /b %ERRORLEVEL%"
    ) -join "`r`n"
    Set-Content -LiteralPath $ShimPath -Value $ShimBody -Encoding ASCII
    Write-Host "  [+] Hardened CLI shim ready: $ShimPath" -ForegroundColor Green
}

function Set-PrivacyUserEnvVars {
    $Vars = [ordered]@{
        "CODEGRAPH_TELEMETRY"       = "0"
        "CODEGRAPH_NO_UPDATE_CHECK" = "1"
        "CODEGRAPH_NO_DOWNLOAD"     = "1"
    }
    foreach ($Key in $Vars.Keys) {
        try {
            [System.Environment]::SetEnvironmentVariable($Key, $Vars[$Key], "User")
        } catch {
            Write-Warning "Could not persist User env var ${Key}: $($_.Exception.Message)"
        }
    }
}

function Invoke-HardenedVerify {
    $RuntimeFlags = @("--liftoff-only", "--disable-warning=ExperimentalWarning", "--max-semi-space-size=16", $EntryJs)
    try {
        $null = & $NodeExe @RuntimeFlags telemetry off 2>&1
        Write-Host "  [+] Telemetry state set to OFF" -ForegroundColor Green
    } catch {
        Write-Warning "Could not persist 'codegraph telemetry off' config: $($_.Exception.Message)"
    }

    $VerOut = (& $NodeExe @RuntimeFlags --version 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($VerOut)) {
        throw "CodeGraph verification failed (exit $LASTEXITCODE): $VerOut"
    }
    Write-Host "  [+] Verified CodeGraph version: $VerOut" -ForegroundColor Green
}

function Resolve-TargetSha256([string]$WorkDir) {
    $NormalizedExpected = $ExpectedSha256.Trim().ToLowerInvariant()
    if ($TargetVersion -eq "v1.6.4" -or $NormalizedExpected -ne $DefaultV164Sha) {
        if ($NormalizedExpected -notmatch "^[0-9a-f]{64}$") {
            throw "Invalid SHA-256 digest provided: $ExpectedSha256"
        }
        return $NormalizedExpected
    }

    $SumsUrl = "https://github.com/$Repo/releases/download/$TargetVersion/SHA256SUMS"
    $SumsFile = Join-Path $WorkDir "SHA256SUMS"
    Write-Host "  [*] Fetching SHA256SUMS for $TargetVersion ..." -ForegroundColor Yellow
    & curl.exe -fsSL $SumsUrl -o $SumsFile
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $SumsFile)) {
        throw "Fail-closed: unable to download SHA256SUMS from $SumsUrl"
    }

    foreach ($Line in Get-Content -LiteralPath $SumsFile) {
        if ($Line.Trim() -match "^([0-9a-fA-F]{64})\s+\*?(.+)$") {
            $Hash = $Matches[1].ToLowerInvariant()
            $FileLeaf = Split-Path -Leaf $Matches[2].Trim()
            if ($FileLeaf -eq $AssetName) {
                return $Hash
            }
        }
    }
    throw "Fail-closed: $AssetName entry not found in SHA256SUMS for $TargetVersion"
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Setting up CodeGraph ($TargetVersion) on Drive $Drive\ " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

if ((Test-Path -LiteralPath $NodeExe) -and (Test-Path -LiteralPath $EntryJs) -and (-not $Force)) {
    Write-Host "  [i] CodeGraph already installed at $InstallDir" -ForegroundColor Green
    Write-HardenedShim
    Set-PrivacyUserEnvVars
    Invoke-HardenedVerify
    exit 0
}

New-Item -ItemType Directory -Path $RootDir -Force | Out-Null
$WorkDir = Join-Path $RootDir ".staging-install"
if (Test-Path -LiteralPath $WorkDir) {
    Remove-Item -LiteralPath $WorkDir -Recurse -Force
}
$ExtractDir = Join-Path $WorkDir "extracted"
New-Item -ItemType Directory -Path $ExtractDir -Force | Out-Null

$UsedLocalTmpZip = $false
try {
    if (-not [string]::IsNullOrWhiteSpace($LocalZip)) {
        if (-not (Test-Path -LiteralPath $LocalZip)) {
            throw "Provided -LocalZip path does not exist: $LocalZip"
        }
        $ZipPath = (Resolve-Path -LiteralPath $LocalZip).ProviderPath
        $ZipLeaf = Split-Path -Leaf $ZipPath
        $ZipParent = Split-Path -Parent $ZipPath
        if (($ZipParent.TrimEnd("\") -ieq $RootDir.TrimEnd("\")) -and ($ZipLeaf -like ".tmp-*")) {
            $UsedLocalTmpZip = $true
        }
        Write-Host "  [*] Using local archive: $ZipPath" -ForegroundColor Yellow
    } else {
        $ZipPath = Join-Path $WorkDir $AssetName
        $ZipUrl = "https://github.com/$Repo/releases/download/$TargetVersion/$AssetName"
        Write-Host "  [*] Downloading $ZipUrl ..." -ForegroundColor Yellow
        & curl.exe -fsSL $ZipUrl -o $ZipPath
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $ZipPath)) {
            throw "Download failed (exit $LASTEXITCODE) for $ZipUrl"
        }
    }

    $TargetSha = Resolve-TargetSha256 -WorkDir $WorkDir
    $ActualSha = (Get-FileHash -LiteralPath $ZipPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($ActualSha -ne $TargetSha) {
        throw "SHA-256 mismatch! Expected $TargetSha, got $ActualSha"
    }
    Write-Host "  [+] SHA-256 verified: $ActualSha" -ForegroundColor Green

    $TarExe = Join-Path $env:SystemRoot "System32\tar.exe"
    if (-not (Test-Path -LiteralPath $TarExe)) {
        throw "System tar.exe not found at $TarExe"
    }
    Write-Host "  [*] Extracting archive cleanly via bsdtar ..." -ForegroundColor Yellow
    & $TarExe -xf $ZipPath -C $ExtractDir --strip-components=1
    if ($LASTEXITCODE -ne 0) {
        throw "tar.exe extraction failed with exit code $LASTEXITCODE"
    }

    $StagedNode = Join-Path $ExtractDir "node.exe"
    $StagedEntry = Join-Path $ExtractDir "lib\dist\bin\codegraph.js"
    if (-not (Test-Path -LiteralPath $StagedNode) -or -not (Test-Path -LiteralPath $StagedEntry)) {
        throw "Extracted bundle is incomplete (missing node.exe or lib\dist\bin\codegraph.js)."
    }

    $BackupDir = Join-Path $WorkDir "previous-current"
    $HadExisting = Test-Path -LiteralPath $InstallDir
    if ($HadExisting) {
        if (-not $Force) {
            throw "Install directory already exists without -Force: $InstallDir"
        }
        [System.IO.Directory]::Move($InstallDir, $BackupDir)
    }

    try {
        [System.IO.Directory]::Move($ExtractDir, $InstallDir)
    } catch {
        if ($HadExisting -and (Test-Path -LiteralPath $BackupDir) -and -not (Test-Path -LiteralPath $InstallDir)) {
            [System.IO.Directory]::Move($BackupDir, $InstallDir)
        }
        throw
    }

    Write-Host "  [+] Installed CodeGraph to $InstallDir" -ForegroundColor Green
} finally {
    Remove-Item -LiteralPath $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
    if ($UsedLocalTmpZip -and (Test-Path -LiteralPath $ZipPath)) {
        Remove-Item -LiteralPath $ZipPath -Force -ErrorAction SilentlyContinue
    }
}

Write-HardenedShim
Set-PrivacyUserEnvVars
Invoke-HardenedVerify
