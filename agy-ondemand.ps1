<#
.SYNOPSIS
    On-Demand Tool & Skill Pack Toggle for Antigravity (AGY)
.DESCRIPTION
    Manages on-demand plugins, skill packs, and heavy workflows (such as EGM,
    GDM Science Skills, Google Antigravity SDK, CLI-Hub / CLI-Anything, Papermorph)
    so you can mount/enable them when needed or unmount/disable them to keep
    everyday prompt context ultra-lean.
.EXAMPLE
    .\agy-ondemand.ps1 status
    .\agy-ondemand.ps1 enable egm
    .\agy-ondemand.ps1 disable egm
    .\agy-ondemand.ps1 enable science
    .\agy-ondemand.ps1 enable sdk
    .\agy-ondemand.ps1 enable cli-hub
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0, Mandatory = $false)]
    [ValidateSet("status", "enable", "disable", "list")]
    [string]$Action = "status",

    [Parameter(Position = 1, Mandatory = $false)]
    [ValidateSet("egm", "science", "sdk", "cli-hub", "cli-anything", "cli-matrix", "cli-skills", "docling", "pydantic-ai", "dignified-python", "papermorph", "all")]
    [string]$Target = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot
$Drive = (Split-Path -Qualifier $RepoRoot).ToUpper()
if (-not (Test-Path "$Drive\tools") -and (Test-Path "D:\tools")) { $Drive = "D:" }
elseif (-not (Test-Path "$Drive\tools") -and (Test-Path "E:\tools")) { $Drive = "E:" }

$GeminiConfig = Join-Path $HOME ".gemini\config"
$SkillsDir = Join-Path $GeminiConfig "skills"
$PluginsDir = Join-Path $GeminiConfig "plugins"
New-Item -ItemType Directory -Path $SkillsDir -Force | Out-Null
New-Item -ItemType Directory -Path $PluginsDir -Force | Out-Null

$Catalog = [ordered]@{
    "egm" = @{
        Name        = "Elephant-Goldfish Model (EGM)"
        Type        = "Plugin + 7 On-Demand Skills (egm-brainstorm, egm-draft, egm-review, egm-resolve, egm-drift-report, egm-bootstrap, egm-review-loop)"
        Source      = if (Test-Path "$Drive\tools\plugins\elephant-goldfish-model") { "$Drive\tools\plugins\elephant-goldfish-model" } else { Join-Path $RepoRoot "on-demand\elephant-goldfish-model" }
        MountPath   = Join-Path $PluginsDir "elephant-goldfish-model"
        SkillMounts = @(
            "egm-bootstrap", "egm-brainstorm", "egm-draft",
            "egm-drift-report", "egm-resolve", "egm-review", "egm-review-loop"
        )
    }
    "science" = @{
        Name        = "Google DeepMind Science Skills (36 Scientific Skills)"
        Type        = "Plugin / Skill Pack (Genomics, Chem, AlphaFold, Literature, etc.)"
        Source      = if (Test-Path "$Drive\skillsmd_backup\science") { "$Drive\skillsmd_backup\science" } else { Join-Path $RepoRoot "on-demand\science" }
        MountPath   = Join-Path $PluginsDir "science"
        SkillMounts = @()
    }
    "sdk" = @{
        Name        = "Google Antigravity Python SDK Skill"
        Type        = "Skill (google-antigravity-sdk)"
        Source      = Join-Path $RepoRoot "on-demand\google-antigravity-sdk"
        MountPath   = Join-Path $SkillsDir "google-antigravity-sdk"
        SkillMounts = @()
    }
    "cli-hub" = @{
        Name        = "CLI-Hub Meta-Skill (Discover Agent-Native CLIs)"
        Type        = "Skill (cli-hub-meta-skill)"
        Source      = Join-Path $RepoRoot "on-demand\cli-hub-meta-skill"
        MountPath   = Join-Path $SkillsDir "cli-hub-meta-skill"
        SkillMounts = @()
    }
    "cli-anything" = @{
        Name        = "CLI-Anything Generator & Harness Plugin"
        Type        = "Plugin (cli-anything-plugin)"
        Source      = Join-Path $RepoRoot "on-demand\cli-anything-plugin"
        MountPath   = Join-Path $PluginsDir "cli-anything-plugin"
        SkillMounts = @()
    }
    "cli-matrix" = @{
        Name        = "CLI-Hub Capability Matrices (3d-cad, game-dev, image-design, knowledge-research, video-creation)"
        Type        = "5 Multi-Tool Workflow Matrices"
        Source      = Join-Path $RepoRoot "on-demand\cli-hub-matrix"
        MountPath   = Join-Path $SkillsDir "cli-hub-matrix-video-creation"
        MatrixDirs  = @("3d-cad", "game-development", "image-design", "knowledge-research", "video-creation")
        SkillMounts = @()
    }
    "docling" = @{
        Name        = "Docling Document Converter Skill (PDF/DOCX/PPTX/OCR/VLM -> MD/JSON)"
        Type        = "Skill (docling)"
        Source      = Join-Path $RepoRoot "on-demand\docling"
        MountPath   = Join-Path $SkillsDir "docling"
        SkillMounts = @()
    }
    "pydantic-ai" = @{
        Name        = "Building Pydantic AI Agents Skill"
        Type        = "Skill (building-pydantic-ai-agents)"
        Source      = Join-Path $RepoRoot "on-demand\building-pydantic-ai-agents"
        MountPath   = Join-Path $SkillsDir "building-pydantic-ai-agents"
        SkillMounts = @()
    }
    "dignified-python" = @{
        Name        = "Dignified Python Production Standards (Python 3.10-3.13)"
        Type        = "Skill (dignified-python)"
        Source      = Join-Path $RepoRoot "on-demand\dignified-python"
        MountPath   = Join-Path $SkillsDir "dignified-python"
        SkillMounts = @()
    }
    "papermorph" = @{
        Name        = "Papermorph (Animated Web Books, Picture Books & Shorts)"
        Type        = "Skill (papermorph)"
        Source      = Join-Path $RepoRoot "skills\papermorph"
        MountPath   = Join-Path $SkillsDir "papermorph"
        SkillMounts = @()
    }
}

function Show-Status {
    Write-Host "==========================================================================" -ForegroundColor Cyan
    Write-Host "  Antigravity On-Demand Tools & Skill Packs Status ($Drive\)" -ForegroundColor Cyan
    Write-Host "==========================================================================" -ForegroundColor Cyan
    foreach ($Key in $Catalog.Keys) {
        $Entry = $Catalog[$Key]
        $Mounted = Test-Path $Entry.MountPath
        $StateStr = if ($Mounted) { "[ENABLED] " } else { "[ON-DEMAND / STANDBY]" }
        $Color = if ($Mounted) { "Green" } else { "DarkGray" }
        Write-Host ("  {0,-14} {1,-22} {2}" -f $Key, $StateStr, $Entry.Name) -ForegroundColor $Color
    }
    Write-Host ""
    Write-Host "  External On-Demand Toolkits on $Drive\:" -ForegroundColor Yellow
    $Toolkits = @(
        @{ Name = "Antigravity Controller"; Path = "$Drive\antigravity-controller\run_controller.ps1" },
        @{ Name = "Desktop GUI Automation"; Path = "$Drive\DesktopAutomation\README.md" },
        @{ Name = "Excel Automation Hub";   Path = "$Drive\ExcelAutomation\openpyxl_demo.py" },
        @{ Name = "Lab API Observer";       Path = "$Drive\lab-api-observer\src\observer.js" },
        @{ Name = "Spec PDF Downloader";    Path = "$Drive\side_projects\spec_downloader\index.js" },
        @{ Name = "Sherlock Social OSINT";  Path = "$Drive\tools\sherlock\check_social.ps1" },
        @{ Name = "Kensaku Local Search";   Path = "$Drive\tools\kensaku\install-verify.ps1" },
        @{ Name = "Herdr Multi-Terminal";    Path = "$Drive\tools\setup_herdr_suite.ps1" },
        @{ Name = "REA Reverse Engineering"; Path = "$Drive\tools\rea\scripts\rea.mjs" },
        @{ Name = "Zero-Breach Toolkit";     Path = "$Drive\tools\Zero-Breach-Toolkit\run.ps1" }
    )
    foreach ($Tk in $Toolkits) {
        $Exists = Test-Path $Tk.Path
        $Mark = if ($Exists) { "[READY]" } else { "[NOT DEPLOYED]" }
        $Col = if ($Exists) { "Green" } else { "DarkYellow" }
        Write-Host ("  {0,-26} {1,-16} {2}" -f $Tk.Name, $Mark, $Tk.Path) -ForegroundColor $Col
    }
    Write-Host "==========================================================================" -ForegroundColor Cyan
    Write-Host "Usage: .\agy-ondemand.ps1 enable <egm|science|sdk|cli-hub|cli-anything|cli-matrix|docling|pydantic-ai|dignified-python|papermorph|all>"
    Write-Host "       .\agy-ondemand.ps1 disable <pack>"
}

function Enable-Pack([string]$Key) {
    $Entry = $Catalog[$Key]
    if (-not (Test-Path $Entry.Source)) {
        Write-Error "Source for '$Key' not found at $($Entry.Source)"
        return
    }
    if ($Entry.MatrixDirs) {
        foreach ($M in $Entry.MatrixDirs) {
            $MSrc = Join-Path $Entry.Source $M
            $MDst = Join-Path $SkillsDir "cli-hub-matrix-$M"
            if (Test-Path $MDst) {
                Remove-Item -Path $MDst -Recurse -Force -ErrorAction SilentlyContinue
            }
            New-Item -ItemType Junction -Path $MDst -Target $MSrc | Out-Null
            Write-Host "[+] Enabled matrix skill: cli-hub-matrix-$M" -ForegroundColor Green
        }
        return
    }
    if (Test-Path $Entry.MountPath) {
        Remove-Item -Path $Entry.MountPath -Recurse -Force -ErrorAction SilentlyContinue
    }
    New-Item -ItemType Junction -Path $Entry.MountPath -Target $Entry.Source | Out-Null
    Write-Host "[+] Enabled '$Key' -> $($Entry.MountPath)" -ForegroundColor Green

    # For EGM, also expose the 7 egm-* skills directly if requested so slash commands (/egm-draft, /egm-review) work everywhere
    if ($Entry.SkillMounts.Count -gt 0) {
        foreach ($Sk in $Entry.SkillMounts) {
            $SkSrc = Join-Path $Entry.Source "skills\$Sk"
            $SkDst = Join-Path $SkillsDir $Sk
            if ((Test-Path $SkSrc) -and (-not (Test-Path $SkDst))) {
                New-Item -ItemType Junction -Path $SkDst -Target $SkSrc | Out-Null
                Write-Host "    [+] Mounted EGM skill: $Sk" -ForegroundColor DarkGreen
            }
        }
    }
}

function Disable-Pack([string]$Key) {
    $Entry = $Catalog[$Key]
    if ($Entry.MatrixDirs) {
        foreach ($M in $Entry.MatrixDirs) {
            $MDst = Join-Path $SkillsDir "cli-hub-matrix-$M"
            if (Test-Path $MDst) {
                $Item = Get-Item $MDst -Force
                if ($Item.LinkType) { cmd.exe /c "rmdir `"$MDst`"" | Out-Null }
                else { Remove-Item -Path $MDst -Recurse -Force }
                Write-Host "[-] Disabled matrix skill: cli-hub-matrix-$M" -ForegroundColor Yellow
            }
        }
        return
    }
    if (Test-Path $Entry.MountPath) {
        $Item = Get-Item $Entry.MountPath -Force
        if ($Item.LinkType) {
            cmd.exe /c "rmdir `"$($Entry.MountPath)`"" | Out-Null
        } else {
            Remove-Item -Path $Entry.MountPath -Recurse -Force
        }
        Write-Host "[-] Disabled '$Key' (removed $($Entry.MountPath))" -ForegroundColor Yellow
    } else {
        Write-Host "[i] '$Key' is already disabled." -ForegroundColor Gray
    }

    if ($Entry.SkillMounts.Count -gt 0) {
        foreach ($Sk in $Entry.SkillMounts) {
            $SkDst = Join-Path $SkillsDir $Sk
            if (Test-Path $SkDst) {
                $Item = Get-Item $SkDst -Force
                if ($Item.LinkType) {
                    cmd.exe /c "rmdir `"$SkDst`"" | Out-Null
                } else {
                    Remove-Item -Path $SkDst -Recurse -Force
                }
                Write-Host "    [-] Unmounted EGM skill: $Sk" -ForegroundColor DarkYellow
            }
        }
    }
}

if ($Action -in @("status", "list") -or [string]::IsNullOrWhiteSpace($Target)) {
    Show-Status
    exit 0
}

$TargetsToRun = if ($Target -eq "all") { $Catalog.Keys } else { @($Target) }
foreach ($T in $TargetsToRun) {
    if ($Action -eq "enable") {
        Enable-Pack -Key $T
    } elseif ($Action -eq "disable") {
        Disable-Pack -Key $T
    }
}
