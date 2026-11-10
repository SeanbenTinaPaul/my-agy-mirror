param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

# 1. Resolve active secondary drive
$Drive = Split-Path -Qualifier (Get-Location)
if (-not $Drive -or ($Drive -ne "E:" -and $Drive -ne "D:")) {
    if (Test-Path "E:\") { $Drive = "E:" }
    elseif (Test-Path "D:\") { $Drive = "D:" }
    else { $Drive = "E:" }
}

$Exe = "$Drive\tools\omniget\omniget-cli.exe"

# 2. Check if installed; if missing, suggest running install_omniget.ps1
if (-not (Test-Path $Exe)) {
    if (Test-Path "E:\tools\omniget\omniget-cli.exe") {
        $Exe = "E:\tools\omniget\omniget-cli.exe"
    } elseif (Test-Path "D:\tools\omniget\omniget-cli.exe") {
        $Exe = "D:\tools\omniget\omniget-cli.exe"
    } else {
        Write-Warning "omniget-cli.exe was not found in $Drive\tools\omniget\."
        Write-Host "Run the bootstrap installer to download portable binaries:" -ForegroundColor Cyan
        Write-Host "  powershell -ExecutionPolicy Bypass -File `"$PSScriptRoot\install_omniget.ps1`"" -ForegroundColor Yellow
        exit 1
    }
}

& $Exe @Args
