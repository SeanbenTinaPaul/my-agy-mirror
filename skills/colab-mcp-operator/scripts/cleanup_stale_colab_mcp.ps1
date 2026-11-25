<#
.SYNOPSIS
    Inspect or clean up orphaned local colab-mcp.exe processes on Windows.
.DESCRIPTION
    Lists running colab-mcp.exe processes (useful when Colab shows
    "Disconnected from the local Colab MCP server" due to stale port bindings).
    Runs in read-only dry-run mode unless -Kill is explicitly passed.
.PARAMETER Kill
    Terminate all running colab-mcp.exe processes via Stop-Process -Force.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [switch]$Kill
)

$ErrorActionPreference = "Stop"

$procs = @(Get-Process -Name "colab-mcp" -ErrorAction SilentlyContinue)
if ($procs.Count -eq 0) {
    Write-Output "No colab-mcp.exe processes running."
    exit 0
}

Write-Output "Found $($procs.Count) colab-mcp.exe process(es):"
$procs | Select-Object Id, ProcessName, StartTime, Path | Format-Table -AutoSize

if (-not $Kill) {
    Write-Output "Dry-run only. Re-run with -Kill to terminate stale process(es)."
    exit 0
}

foreach ($p in $procs) {
    Stop-Process -Id $p.Id -Force
    Write-Output "Stopped PID $($p.Id) ($($p.ProcessName))."
}

Start-Sleep -Milliseconds 300
$remaining = @(Get-Process -Name "colab-mcp" -ErrorAction SilentlyContinue)
if ($remaining.Count -ne 0) {
    Write-Error "Failed to terminate $($remaining.Count) colab-mcp.exe process(es)."
    exit 1
}

Write-Output "All stale colab-mcp.exe processes cleared."
exit 0
