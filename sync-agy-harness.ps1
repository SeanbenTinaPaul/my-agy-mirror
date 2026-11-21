<#
.SYNOPSIS
    Antigravity (AGY) Harness Mirror Setup & Cross-Rig Synchronizer
.DESCRIPTION
    Synchronizes the complete Antigravity Harness between:
      - Rig 1 (Lenovo Laptop): Secondary storage on Drive E:
      - Rig 2 (Desktop Workstation): Secondary storage on Drive D:
    Deploys skills, rules, plugins, hooks.json, mcp_config.json, external tools
    (harness2, sysinternals, Zero-Breach-Toolkit, drive_C_cache_store), and
    automatically rewrites drive-letter & user-profile paths for the target rig.
.PARAMETER Drive
    Target secondary drive letter (e.g., "D:" for Desktop Workstation, "E:" for Lenovo Laptop).
    Auto-detects if omitted.
.PARAMETER Export
    Export live config from ~/.gemini/config and Harness2 memory into this mirror repository.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidatePattern("^[A-Za-z]:?$")]
    [string]$Drive = "",

    [Parameter(Mandatory = $false)]
    [switch]$Export
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot

# 1. Resolve Target Secondary Drive (E: on Lenovo, D: on Desktop Workstation)
if ([string]::IsNullOrWhiteSpace($Drive)) {
    $RepoDrive = (Split-Path -Qualifier $RepoRoot).ToUpper()
    if ($RepoDrive -in @("D:", "E:")) {
        $Drive = $RepoDrive
    } elseif (Test-Path "D:\") {
        $Drive = "D:"
    } elseif (Test-Path "E:\") {
        $Drive = "E:"
    } else {
        Write-Error "Could not auto-detect secondary drive (D: or E:). Pass -Drive 'D:' or -Drive 'E:'."
        exit 1
    }
}
if (-not $Drive.EndsWith(":")) {
    $Drive = "${Drive}:"
}
$Drive = $Drive.ToUpper()
$DriveLetter = $Drive.Substring(0, 1)

$UserHome = $HOME
$UserHomeEscaped = $UserHome.Replace("\", "\\")
$GeminiConfig = Join-Path $UserHome ".gemini\config"

# Handle -Export mode (Live AGY config -> Mirror Repository)
if ($Export) {
    Write-Host "==================================================================" -ForegroundColor Magenta
    Write-Host "  Antigravity (AGY) Harness Mirror — Export Live Config to Mirror" -ForegroundColor Magenta
    Write-Host "==================================================================" -ForegroundColor Magenta
    Write-Host "[*] Source Config   : $GeminiConfig"
    Write-Host "[*] Target Mirror   : $RepoRoot"
    Write-Host "[*] Secondary Drive : $Drive\"
    Write-Host ""

    foreach ($Sub in @("skills", "rules", "plugins")) {
        $SrcDir = Join-Path $GeminiConfig $Sub
        $DstDir = Join-Path $RepoRoot $Sub
        if (Test-Path $SrcDir) {
            New-Item -ItemType Directory -Path $DstDir -Force | Out-Null
            Copy-Item -Path "$SrcDir\*" -Destination $DstDir -Recurse -Force
            Write-Host "  [+] Exported: $DstDir" -ForegroundColor Green
        }
    }

    foreach ($CfgFile in @("hooks.json", "mcp_config.json")) {
        $SrcFile = Join-Path $GeminiConfig $CfgFile
        $DstFile = Join-Path $RepoRoot "config\$CfgFile"
        if (Test-Path $SrcFile) {
            Copy-Item -Path $SrcFile -Destination $DstFile -Force
            Write-Host "  [+] Exported: $DstFile" -ForegroundColor Green
        }
    }

    $MemIndex = "$Drive\harness2\library\index.json"
    $MemMd = "$Drive\harness2\library\INDEX.md"
    if (Test-Path $MemIndex) {
        Copy-Item -Path $MemIndex -Destination (Join-Path $RepoRoot "external\harness2\library\index.json") -Force
        Write-Host "  [+] Exported Harness2 index.json" -ForegroundColor Green
    }
    if (Test-Path $MemMd) {
        Copy-Item -Path $MemMd -Destination (Join-Path $RepoRoot "external\harness2\library\INDEX.md") -Force
        Write-Host "  [+] Exported Harness2 INDEX.md" -ForegroundColor Green
    }

    $ClIni = "$Drive\tools\CursorLingo\CursorLingo.ini"
    $ClWords = "$Drive\tools\CursorLingo\CursorLingo.words"
    $ClDst = Join-Path $RepoRoot "external\tools\CursorLingo"
    if (Test-Path $ClIni) {
        New-Item -ItemType Directory -Path $ClDst -Force | Out-Null
        Copy-Item -Path $ClIni -Destination (Join-Path $ClDst "CursorLingo.ini") -Force
        if (Test-Path $ClWords) {
            Copy-Item -Path $ClWords -Destination (Join-Path $ClDst "CursorLingo.words") -Force
        }
        Write-Host "  [+] Exported CursorLingo settings & words" -ForegroundColor Green
    }

    if ($DriveLetter -ne "E" -or $UserHome -ne "C:\Users\USER") {
        Write-Host "[*] Normalizing paths to canonical E:\ and C:\Users\USER ..." -ForegroundColor Yellow
        $TextExts = @(".md", ".json", ".py", ".bat", ".cmd", ".ps1", ".txt", ".yaml", ".yml", ".toml")
        $Files = Get-ChildItem -Path @((Join-Path $RepoRoot "skills"), (Join-Path $RepoRoot "rules"), (Join-Path $RepoRoot "plugins"), (Join-Path $RepoRoot "config")) -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object { $TextExts -contains $_.Extension.ToLower() }
        foreach ($File in $Files) {
            try {
                $Raw = [System.IO.File]::ReadAllText($File.FullName, [System.Text.Encoding]::UTF8)
                $Updated = $Raw
                if ($UserHome -ne "C:\Users\USER") {
                    $Updated = $Updated.Replace($UserHomeEscaped, "C:\\Users\\USER")
                    $Updated = $Updated.Replace($UserHome, "C:\Users\USER")
                }
                if ($DriveLetter -ne "E") {
                    $Updated = $Updated.Replace("${DriveLetter}:\\", "E:\\")
                    $Updated = $Updated.Replace("${DriveLetter}:\", "E:\")
                    $Updated = $Updated.Replace("${DriveLetter}:/", "E:/")
                }
                if ($Updated -ne $Raw) {
                    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
                    [System.IO.File]::WriteAllText($File.FullName, $Updated, $Utf8NoBom)
                }
            } catch {}
        }
    }

    Write-Host ""
    Write-Host "==================================================================" -ForegroundColor Magenta
    Write-Host "  Export Complete! Review and push changes to GitHub:" -ForegroundColor Green
    Write-Host "    git -C `"$RepoRoot`" status -s" -ForegroundColor Cyan
    Write-Host "    git -C `"$RepoRoot`" commit -am `"Update harness`"" -ForegroundColor Cyan
    Write-Host "    git -C `"$RepoRoot`" push origin main" -ForegroundColor Cyan
    Write-Host "==================================================================" -ForegroundColor Magenta
    exit 0
}

Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  Antigravity (AGY) Harness Mirror — Rig Synchronizer" -ForegroundColor Cyan
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "[*] Source Repo      : $RepoRoot"
Write-Host "[*] Target Drive     : $Drive\"
Write-Host "[*] User Profile     : $UserHome"
Write-Host "[*] AGY Global Config: $GeminiConfig"
Write-Host ""

# Helper: Rewrite hardcoded E:\ and C:\Users\USER paths in text/config files
function Rewrite-RigPaths {
    param([string]$RootPath)
    $TextExts = @(".md", ".json", ".py", ".bat", ".cmd", ".ps1", ".txt", ".yaml", ".yml", ".toml")
    $Files = Get-ChildItem -Path $RootPath -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $TextExts -contains $_.Extension.ToLower() }

    foreach ($File in $Files) {
        try {
            $Raw = [System.IO.File]::ReadAllText($File.FullName, [System.Text.Encoding]::UTF8)
            $Updated = $Raw

            # Replace user home variations if username differs from USER
            if ($UserHome -ne "C:\Users\USER") {
                $Updated = $Updated.Replace("C:\\Users\\USER", $UserHomeEscaped)
                $Updated = $Updated.Replace("C:\Users\USER", $UserHome)
                $Updated = $Updated.Replace("C:/Users/USER", ($UserHome -replace "\\", "/"))
            }

            # Replace secondary drive letter if target is not E:
            if ($DriveLetter -ne "E") {
                $Updated = $Updated.Replace("E:\\", "${DriveLetter}:\\")
                $Updated = $Updated.Replace("E:\", "${DriveLetter}:\")
                $Updated = $Updated.Replace("E:/", "${DriveLetter}:/")
                $Updated = $Updated.Replace("file:///E:/", "file:///${DriveLetter}:/")
            }

            if ($Updated -ne $Raw) {
                $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
                [System.IO.File]::WriteAllText($File.FullName, $Updated, $Utf8NoBom)
            }
        } catch {
            Write-Warning "Skipped path rewrite on $($File.FullName): $_"
        }
    }
}

# 2. Deploy External Secondary-Drive Tools (<Drive>:\harness2, <Drive>:\tools\..., <Drive>:\drive_C_cache_store)
Write-Host "[1/6] Deploying External Harness Components to $Drive\ ..." -ForegroundColor Yellow

$ExternalMappings = @(
    @{ Src = Join-Path $RepoRoot "external\harness2";                  Dst = "$Drive\harness2" },
    @{ Src = Join-Path $RepoRoot "external\tools\sysinternals";        Dst = "$Drive\tools\sysinternals" },
    @{ Src = Join-Path $RepoRoot "external\tools\Zero-Breach-Toolkit"; Dst = "$Drive\tools\Zero-Breach-Toolkit" },
    @{ Src = Join-Path $RepoRoot "external\tools\sherlock";            Dst = "$Drive\tools\sherlock" },
    @{ Src = Join-Path $RepoRoot "external\tools\kensaku";             Dst = "$Drive\tools\kensaku" },
    @{ Src = Join-Path $RepoRoot "external\tools\omniget";             Dst = "$Drive\tools\omniget" },
    @{ Src = Join-Path $RepoRoot "external\tools\CursorLingo";         Dst = "$Drive\tools\CursorLingo" },
    @{ Src = Join-Path $RepoRoot "external\drive_C_cache_store";       Dst = "$Drive\drive_C_cache_store" },
    @{ Src = Join-Path $RepoRoot "external\antigravity-controller";    Dst = "$Drive\antigravity-controller" },
    @{ Src = Join-Path $RepoRoot "external\DesktopAutomation";         Dst = "$Drive\DesktopAutomation" },
    @{ Src = Join-Path $RepoRoot "external\ExcelAutomation";           Dst = "$Drive\ExcelAutomation" },
    @{ Src = Join-Path $RepoRoot "external\lab-api-observer";          Dst = "$Drive\lab-api-observer" },
    @{ Src = Join-Path $RepoRoot "external\sideProjectScripts";        Dst = "$Drive\sideProjectScripts" },
    @{ Src = Join-Path $RepoRoot "external\Zero-Noise-Procurement";    Dst = "$Drive\side_projects\Zero-Noise-Procurement" },
    @{ Src = Join-Path $RepoRoot "external\spec_downloader";           Dst = "$Drive\side_projects\spec_downloader" },
    @{ Src = Join-Path $RepoRoot "on-demand\elephant-goldfish-model";  Dst = "$Drive\tools\plugins\elephant-goldfish-model" },
    @{ Src = Join-Path $RepoRoot "on-demand\science";                  Dst = "$Drive\skillsmd_backup\science" }
)

foreach ($Map in $ExternalMappings) {
    if (Test-Path $Map.Src) {
        if (-not (Test-Path $Map.Dst)) {
            New-Item -ItemType Directory -Path $Map.Dst -Force | Out-Null
        }
        Copy-Item -Path "$($Map.Src)\*" -Destination $Map.Dst -Recurse -Force
        Rewrite-RigPaths -RootPath $Map.Dst
        Write-Host "  [+] Synced: $($Map.Dst)" -ForegroundColor Green
    }
}

# Copy standalone tool bootstrap scripts (setup_herdr_suite.ps1, vbox scripts)
Get-ChildItem -Path (Join-Path $RepoRoot "external\tools") -File -ErrorAction SilentlyContinue | ForEach-Object {
    $DstScript = Join-Path "$Drive\tools" $_.Name
    Copy-Item -Path $_.FullName -Destination $DstScript -Force
    Rewrite-RigPaths -RootPath $DstScript
    Write-Host "  [+] Synced tool script: $DstScript" -ForegroundColor Green
}

# Create convenient `agy-ondemand` shim in <Drive>:\tools\sysinternals
$OnDemandShim = Join-Path "$Drive\tools\sysinternals" "agy-ondemand.cmd"
$OnDemandPs1 = Join-Path $RepoRoot "agy-ondemand.ps1"
Set-Content -Path $OnDemandShim -Value "@echo off`npowershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$OnDemandPs1`" %*" -Encoding ASCII
Write-Host "  [+] Created CLI shim: $OnDemandShim" -ForegroundColor Green

# 3. Deploy Global Skills, Rules, Plugins, Hooks, and MCP Config (~/.gemini/config)
Write-Host "[2/6] Deploying Skills, Rules, Plugins & Configs to $GeminiConfig ..." -ForegroundColor Yellow

$ConfigDirs = @("skills", "rules", "plugins")
foreach ($Sub in $ConfigDirs) {
    $SrcDir = Join-Path $RepoRoot $Sub
    $DstDir = Join-Path $GeminiConfig $Sub
    if (Test-Path $SrcDir) {
        New-Item -ItemType Directory -Path $DstDir -Force | Out-Null
        # Remove broken junctions in destination before copying
        Get-ChildItem -Path $DstDir -Force -ErrorAction SilentlyContinue | Where-Object { $_.LinkType } | ForEach-Object {
            if (-not (Test-Path $_.FullName)) {
                cmd.exe /c "rmdir `"$($_.FullName)`"" 2>$null
            }
        }
        Copy-Item -Path "$SrcDir\*" -Destination $DstDir -Recurse -Force
        Rewrite-RigPaths -RootPath $DstDir
        Write-Host "  [+] Synced: $DstDir" -ForegroundColor Green
    }
}

foreach ($CfgFile in @("hooks.json", "mcp_config.json")) {
    $SrcFile = Join-Path $RepoRoot "config\$CfgFile"
    $DstFile = Join-Path $GeminiConfig $CfgFile
    if (Test-Path $SrcFile) {
        Copy-Item -Path $SrcFile -Destination $DstFile -Force
        Rewrite-RigPaths -RootPath $DstFile
        Write-Host "  [+] Synced: $DstFile" -ForegroundColor Green
    }
}

# 4. Create Cache Directories & Configure Environment Variables (Preserve C: Drive)
Write-Host "[3/6] Creating Secondary Drive Cache Directories & Environment Variables ..." -ForegroundColor Yellow

$CacheDirs = @(
    "$Drive\npm-cache",
    "$Drive\pip-cache",
    "$Drive\uv\cache",
    "$Drive\uv\tools",
    "$Drive\uv\python",
    "$Drive\uv\bin",
    "$Drive\Download_hub\hf_cache",
    "$Drive\Download_hub\ollama_models",
    "$Drive\tools\ms-playwright"
)
foreach ($Dir in $CacheDirs) {
    if (-not (Test-Path $Dir)) {
        New-Item -ItemType Directory -Path $Dir -Force | Out-Null
    }
}

$EnvVars = @{
    "NPM_CONFIG_CACHE"         = "$Drive\npm-cache"
    "PIP_CACHE_DIR"            = "$Drive\pip-cache"
    "UV_CACHE_DIR"             = "$Drive\uv\cache"
    "UV_TOOL_DIR"              = "$Drive\uv\tools"
    "UV_PYTHON_INSTALL_DIR"    = "$Drive\uv\python"
    "UV_TOOL_BIN_DIR"          = "$Drive\uv\bin"
    "HF_HOME"                  = "$Drive\Download_hub\hf_cache"
    "OLLAMA_MODELS"            = "$Drive\Download_hub\ollama_models"
    "PLAYWRIGHT_BROWSERS_PATH" = "$Drive\tools\ms-playwright"
    "ANONYMIZED_TELEMETRY"             = "false"
    "BROWSER_USE_TELEMETRY"            = "false"
    "OPENRESEARCH_CLI_DISABLE_UPDATE"  = "1"
    "OPENRESEARCH_TELEMETRY"           = "false"
    "CODEGRAPH_TELEMETRY"              = "0"
    "CODEGRAPH_NO_UPDATE_CHECK"        = "1"
    "CODEGRAPH_NO_DOWNLOAD"            = "1"
}

foreach ($Key in $EnvVars.Keys) {
    $Val = $EnvVars[$Key]
    [System.Environment]::SetEnvironmentVariable($Key, $Val, "User")
    Set-Item -Path "Env:\$Key" -Value $Val
}
Write-Host "  [+] User environment variables configured for $Drive\" -ForegroundColor Green

# Configure pip.ini
$PipIniDir = Join-Path $env:APPDATA "pip"
New-Item -ItemType Directory -Path $PipIniDir -Force | Out-Null
$PipIniPath = Join-Path $PipIniDir "pip.ini"
Set-Content -Path $PipIniPath -Value "[global]`ncache-dir = $Drive\pip-cache" -Encoding UTF8
Write-Host "  [+] Configured $PipIniPath" -ForegroundColor Green

# 5. Ensure <Drive>:\tools\sysinternals and <Drive>:\uv\bin are in User PATH
Write-Host "[4/6] Updating User PATH for CLI Shims (`agent-chrome`, `codegraph`, `guard`, `rea`, `skillspector`, `uvx`) ..." -ForegroundColor Yellow

$UserPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
if (-not $UserPath) { $UserPath = "" }
$PathEntries = $UserPath -split ";" | Where-Object { $_ -ne "" }

$RequiredPaths = @("$Drive\tools\sysinternals", "$Drive\uv\bin", "$Drive\tools\agent-access")
$PathChanged = $false
foreach ($Req in $RequiredPaths) {
    if ($PathEntries -notcontains $Req) {
        $PathEntries += $Req
        $PathChanged = $true
        Write-Host "  [+] Added to User PATH: $Req" -ForegroundColor Green
    }
}
if ($PathChanged) {
    $NewUserPath = ($PathEntries -join ";")
    [System.Environment]::SetEnvironmentVariable("Path", $NewUserPath, "User")
    $env:Path = "$env:Path;$($RequiredPaths -join ';')"
}

# 6. Verify / Bootstrap UV & External Virtual Environments Hints
Write-Host "[5/6] Checking UV & Runtime Tooling at $Drive\ ..." -ForegroundColor Yellow
$UvxPath = "$Drive\uv\bin\uvx.exe"
if (-not (Test-Path $UvxPath)) {
    $GlobalUv = Get-Command uvx -ErrorAction SilentlyContinue
    if ($GlobalUv) {
        Copy-Item -Path $GlobalUv.Source -Destination "$Drive\uv\bin\uvx.exe" -Force -ErrorAction SilentlyContinue
        $GlobalUvBin = Join-Path (Split-Path $GlobalUv.Source -Parent) "uv.exe"
        if (Test-Path $GlobalUvBin) {
            Copy-Item -Path $GlobalUvBin -Destination "$Drive\uv\bin\uv.exe" -Force -ErrorAction SilentlyContinue
        }
        Write-Host "  [+] Mirrored uv.exe / uvx.exe into $Drive\uv\bin\" -ForegroundColor Green
    } else {
        Write-Host "  [i] Note: $UvxPath not found yet. Install uv via: powershell -ExecutionPolicy ByPass -c `"irm https://astral.sh/uv/install.ps1 | iex`"" -ForegroundColor DarkYellow
    }
}

# Check / Bootstrap OpenResearch CLI (orx.exe)
$OrxExe = "$Drive\tools\openresearch\bin\orx.exe"
if (-not (Test-Path $OrxExe)) {
    Write-Host "  [*] OpenResearch CLI not found. Running auto-bootstrap at $Drive\tools\openresearch\bin ..." -ForegroundColor Yellow
    $SetupOrxScript = Join-Path $RepoRoot "external\tools\setup_openresearch.ps1"
    if (Test-Path $SetupOrxScript) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SetupOrxScript -Drive $Drive
    }
} else {
    Write-Host "  [+] OpenResearch CLI (orx.exe) present at $OrxExe" -ForegroundColor Green
}

# Check / Bootstrap REA (Reverse Engineer Anything)
$ReaMain = "$Drive\tools\rea\dist\mcp\main.js"
if (-not (Test-Path $ReaMain)) {
    Write-Host "  [*] REA compiled runtime not found. Running auto-bootstrap at $Drive\tools\rea ..." -ForegroundColor Yellow
    $SetupReaScript = Join-Path $RepoRoot "external\tools\setup_rea.ps1"
    if (Test-Path $SetupReaScript) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SetupReaScript -Drive $Drive
    }
} else {
    Write-Host "  [+] REA compiled runtime present at $ReaMain" -ForegroundColor Green
}

# Check / Bootstrap CodeGraph CLI (codegraph.js)
$CodeGraphEntry = "$Drive\tools\codegraph\current\lib\dist\bin\codegraph.js"
if (-not (Test-Path $CodeGraphEntry)) {
    Write-Host "  [*] CodeGraph runtime not found. Running verified auto-bootstrap at $Drive\tools\codegraph ..." -ForegroundColor Yellow
    $SetupCodeGraphScript = Join-Path $RepoRoot "external\tools\setup_codegraph.ps1"
    if (Test-Path $SetupCodeGraphScript) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SetupCodeGraphScript -Drive $Drive
    }
} else {
    Write-Host "  [+] CodeGraph runtime present at $CodeGraphEntry" -ForegroundColor Green
}

# Check / Bootstrap Bitwarden Agent Access (aac.exe + bw.exe)
$AacExe = "$Drive\tools\agent-access\aac.exe"
$BwExe = "$Drive\tools\agent-access\bw.exe"
if ((-not (Test-Path $AacExe)) -or (-not (Test-Path $BwExe))) {
    Write-Host "  [*] Bitwarden Agent Access / CLI not found. Running verified auto-bootstrap at $Drive\tools\agent-access ..." -ForegroundColor Yellow
    $SetupAgentAccessScript = Join-Path $RepoRoot "external\tools\setup_agent_access.ps1"
    if (Test-Path $SetupAgentAccessScript) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $SetupAgentAccessScript -Drive $Drive
    }
} else {
    Write-Host "  [+] Bitwarden Agent Access (aac.exe + bw.exe) present at $Drive\tools\agent-access" -ForegroundColor Green
}

# Ensure CursorLingo Windows Startup Shortcut
$CursorLingoExe = "$Drive\tools\CursorLingo\CursorLingo.exe"
if (Test-Path $CursorLingoExe) {
    try {
        $StartupFolder = [System.Environment]::GetFolderPath("Startup")
        $ShortcutPath = Join-Path $StartupFolder "CursorLingo.lnk"
        if (-not (Test-Path $ShortcutPath)) {
            $WshShell = New-Object -ComObject WScript.Shell
            $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
            $Shortcut.TargetPath = $CursorLingoExe
            $Shortcut.WorkingDirectory = "$Drive\tools\CursorLingo"
            $Shortcut.Description = "CursorLingo Keyboard Layout Indicator"
            $Shortcut.Save()
            Write-Host "  [+] Created CursorLingo Windows Startup shortcut: $ShortcutPath" -ForegroundColor Green
        }
    } catch {
        Write-Warning "Could not update CursorLingo startup shortcut: $_"
    }
}

Write-Host "[6/6] Running Harness² Self-Check ..." -ForegroundColor Yellow
$AgyMem = "$Drive\harness2\agy_memory.py"
if (Test-Path $AgyMem) {
    python $AgyMem ctx-stats
}

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  AGY Harness Mirror Sync Complete! ($Drive\ Ready)" -ForegroundColor Green
Write-Host "==================================================================" -ForegroundColor Cyan
