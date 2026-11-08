# Zero Breach Toolkit PowerShell Launcher
[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ArgsList
)

$RepoRoot = $PSScriptRoot
$PyExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PyExe)) {
    $PyExe = "python"
}

$IndicatorCache = Join-Path $RepoRoot "indicator_cache"
$ScriptPath = Join-Path $RepoRoot "scan\zero-breach-toolkit.py"

& $PyExe -X utf8 $ScriptPath --indicator-cache $IndicatorCache @ArgsList
exit $LASTEXITCODE
