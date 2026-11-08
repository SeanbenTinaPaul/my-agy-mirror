param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$Drive = Split-Path -Qualifier (Get-Location)
if (-not $Drive) { $Drive = "E:" }

$Exe = "$Drive\tools\omniget\omniget-cli.exe"
if (-not (Test-Path $Exe)) {
    # Fallback to E: or D:
    if (Test-Path "E:\tools\omniget\omniget-cli.exe") {
        $Exe = "E:\tools\omniget\omniget-cli.exe"
    } elseif (Test-Path "D:\tools\omniget\omniget-cli.exe") {
        $Exe = "D:\tools\omniget\omniget-cli.exe"
    } else {
        Write-Error "omniget-cli.exe not found on E: or D: drive."
        exit 1
    }
}

& $Exe @Args
