<#
.SYNOPSIS
    Quick runner for Social Life handle and profile checker on E:\tools\sherlock
.EXAMPLE
    .\check_social.ps1 your_handle
    .\check_social.ps1 your_handle --all
    .\check_social.ps1 handle1 handle2 --csv
#>

param(
    [Parameter(Position=0, Mandatory=$true, ValueFromRemainingArguments=$true)]
    [string[]]$ArgsList
)

$PythonExe = "E:\tools\sherlock\.venv\Scripts\python.exe"
$ScriptPy  = "E:\tools\sherlock\check_social.py"

if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment python not found at $PythonExe"
    exit 1
}

& $PythonExe $ScriptPy @ArgsList
