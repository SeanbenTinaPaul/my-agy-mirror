<#
.SYNOPSIS
    1-Click Bootstrap & Builder for REA (Reverse Engineer Anything) on Drive E: / D:
.DESCRIPTION
    Clones morluto/rea into <Drive>:\tools\rea if missing, restores the matching
    Windows x64 native addon from the rea-agents npm tarball, aligns the Node 24.x
    floor if running Node 24.18.0..24.22.0, installs npm dependencies with cache
    redirected to <Drive>:\npm-cache, builds the runtime and skill bundle, and
    verifies `rea --version`.
.PARAMETER Drive
    Target secondary drive (e.g. "E:" or "D:"). Auto-detects if omitted.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidatePattern("^[A-Za-z]:?$")]
    [string]$Drive = ""
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($Drive)) {
    $RepoDrive = (Split-Path -Qualifier $PSScriptRoot).ToUpper()
    if ($RepoDrive -in @("D:", "E:")) { $Drive = $RepoDrive }
    elseif (Test-Path "D:\") { $Drive = "D:" }
    elseif (Test-Path "E:\") { $Drive = "E:" }
    else { $Drive = "E:" }
}
if (-not $Drive.EndsWith(":")) { $Drive = "${Drive}:" }
$Drive = $Drive.ToUpper()

$ReaDir = "$Drive\tools\rea"
$NpmCache = "$Drive\npm-cache"

# Resolve Node.js & npm (prefer secondary drive portable/installed toolchain)
$NodeExe = "$Drive\nodejs\node.exe"
$NpmCmd = "$Drive\nodejs\npm.cmd"
if (-not (Test-Path $NodeExe)) {
    $NodeInfo = Get-Command node -ErrorAction SilentlyContinue
    if (-not $NodeInfo) { Write-Error "Node.js not found. Install Node.js 22.23.4+, 24.18.0+, or 26.12.1+ first."; exit 1 }
    $NodeExe = $NodeInfo.Source
}
if (-not (Test-Path $NpmCmd)) {
    $NpmInfo = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $NpmInfo) { $NpmInfo = Get-Command npm -ErrorAction SilentlyContinue }
    if (-not $NpmInfo) { Write-Error "npm not found alongside Node.js."; exit 1 }
    $NpmCmd = $NpmInfo.Source
}

$NodeDir = Split-Path $NodeExe -Parent
$env:PATH = "$NodeDir;$env:PATH"
$env:NPM_CONFIG_CACHE = $NpmCache
$env:HUSKY = "0"
New-Item -ItemType Directory -Path $NpmCache -Force | Out-Null

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Setting up REA (Reverse Engineer Anything) on $Drive\   " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Clone repo if missing
if (-not (Test-Path (Join-Path $ReaDir "package.json"))) {
    Write-Host "  [*] Cloning https://github.com/morluto/rea.git into $ReaDir ..." -ForegroundColor Yellow
    New-Item -ItemType Directory -Path "$Drive\tools" -Force | Out-Null
    & git clone "https://github.com/morluto/rea.git" $ReaDir
    if ($LASTEXITCODE -ne 0) { throw "git clone failed with exit code $LASTEXITCODE" }
} else {
    Write-Host "  [i] REA checkout already present at $ReaDir" -ForegroundColor Green
}

$PkgJson = Get-Content (Join-Path $ReaDir "package.json") -Raw | ConvertFrom-Json
$ReaVersion = $PkgJson.version
$NodeVersionStr = (& $NodeExe -p "process.versions.node").Trim()
Write-Host "  [*] REA version: $ReaVersion | Node.js: $NodeVersionStr" -ForegroundColor Gray

# 2. Align Node 24.18.0 floor if running Node 24.18.0 .. 24.22.0
$NodeParts = $NodeVersionStr.Split(".")
if ($NodeParts.Length -eq 3 -and [int]$NodeParts[0] -eq 24 -and [int]$NodeParts[1] -ge 18 -and (([int]$NodeParts[1] -lt 22) -or ([int]$NodeParts[1] -eq 22 -and [int]$NodeParts[2] -lt 1))) {
    Write-Host "  [*] Aligning Node 24.x floor to 24.18.0 for local Node $NodeVersionStr ..." -ForegroundColor Yellow
    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    foreach ($RelPath in @(".nvmrc", "package.json", "package-lock.json", "src\domain\runtimeVersion.ts")) {
        $TargetFile = Join-Path $ReaDir $RelPath
        if (Test-Path $TargetFile) {
            $Raw = [System.IO.File]::ReadAllText($TargetFile, [System.Text.Encoding]::UTF8)
            $Updated = $Raw.Replace("24.22.1", "24.18.0")
            if ($Updated -ne $Raw) {
                [System.IO.File]::WriteAllText($TargetFile, $Updated, $Utf8NoBom)
                Write-Host "    [+] Updated $RelPath" -ForegroundColor DarkGreen
            }
        }
    }
}

# 3. Restore matching Windows x64 native addon from npm tarball if missing/mismatched
$NativeDir = Join-Path $ReaDir "native\windows\build"
$ManifestPath = Join-Path $NativeDir "manifest.json"
$AddonPath = Join-Path $NativeDir "rea-windows-x64.node"
$NeedNative = (-not (Test-Path $ManifestPath)) -or (-not (Test-Path $AddonPath))
if (-not $NeedNative) {
    try {
        $CurManifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json
        if ($CurManifest.packageVersion -ne $ReaVersion) { $NeedNative = $true }
    } catch {
        $NeedNative = $true
    }
}

if ($NeedNative) {
    Write-Host "  [*] Restoring Windows native addon for rea-agents@$ReaVersion ..." -ForegroundColor Yellow
    $TempDir = Join-Path $ReaDir ".cache\tarball-extract"
    if (Test-Path $TempDir) { Remove-Item -Recurse -Force $TempDir }
    New-Item -ItemType Directory -Path $TempDir -Force | Out-Null
    Push-Location $TempDir
    try {
        $TarballName = (& $NpmCmd pack "rea-agents@$ReaVersion" | Select-Object -Last 1).Trim()
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path $TarballName)) {
            throw "npm pack rea-agents@$ReaVersion failed"
        }
        $TarExe = Join-Path $env:SystemRoot "System32\tar.exe"
        & $TarExe -xzf $TarballName "package/native/windows/build/manifest.json" "package/native/windows/build/rea-windows-x64.node"
        if ($LASTEXITCODE -ne 0) { throw "tar extraction failed" }
        New-Item -ItemType Directory -Path $NativeDir -Force | Out-Null
        Copy-Item -Force "package\native\windows\build\manifest.json" $ManifestPath
        Copy-Item -Force "package\native\windows\build\rea-windows-x64.node" $AddonPath
        Write-Host "  [+] Restored native/windows/build artifacts" -ForegroundColor Green
    } finally {
        Pop-Location
        Remove-Item -Recurse -Force $TempDir -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "  [i] Windows native addon already present for v$ReaVersion" -ForegroundColor Green
}

# 4. Install dependencies, verify native addon, generate metadata, and build
Push-Location $ReaDir
try {
    if (-not (Test-Path (Join-Path $ReaDir "node_modules\.package-lock.json"))) {
        Write-Host "  [*] Installing dependencies with npm ci --ignore-scripts ..." -ForegroundColor Yellow
        & $NpmCmd ci --ignore-scripts
        if ($LASTEXITCODE -ne 0) { throw "npm ci failed with exit code $LASTEXITCODE" }
    } else {
        Write-Host "  [i] node_modules already installed" -ForegroundColor Green
    }

    Write-Host "  [*] Running scripts/prepare.mjs ..." -ForegroundColor Yellow
    & $NodeExe "scripts/prepare.mjs"
    if ($LASTEXITCODE -ne 0) { throw "scripts/prepare.mjs failed" }

    Write-Host "  [*] Verifying Windows native artifact ..." -ForegroundColor Yellow
    & $NodeExe "scripts/verify-windows-native-artifact.mjs"
    if ($LASTEXITCODE -ne 0) { throw "verify-windows-native-artifact.mjs failed" }

    Write-Host "  [*] Generating package metadata and building runtime + skill ..." -ForegroundColor Yellow
    & $NpmCmd run metadata:generate
    if ($LASTEXITCODE -ne 0) { throw "npm run metadata:generate failed" }

    & $NpmCmd run build:cached
    if ($LASTEXITCODE -ne 0) { throw "npm run build:cached failed" }

    $BuiltVersion = (& $NodeExe "scripts/rea.mjs" --version).Trim()
    if ($LASTEXITCODE -ne 0) { throw "rea --version verification failed" }
    Write-Host "  [+] REA v$BuiltVersion built and verified at $ReaDir" -ForegroundColor Green
} finally {
    Pop-Location
}
