param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Error "Virtual environment not found at $python"
    exit 1
}

& $python cli.py $Arguments
