$ErrorActionPreference = "Stop"
$dest = "E:\tools\kensaku"
New-Item -ItemType Directory -Force -Path "$dest\data" | Out-Null
New-Item -ItemType Directory -Force -Path "$dest\webview2-data" | Out-Null

$downloads = @(
    @{
        Name = "kensaku-portable-1.0.12-x64.zip"
        Url  = "https://github.com/yjid/kensaku/releases/download/v1.0.12/kensaku-portable-1.0.12-x64.zip"
        Sha256 = "beb279243285acf463c5f06d0a40296c8b39346dd9ec8b89f5371a8d51123e85"
        Out  = "$dest\kensaku-portable-1.0.12-x64.zip"
    },
    @{
        Name = "kensaku-cli-windows-x86_64.exe"
        Url  = "https://github.com/yjid/kensaku/releases/download/v1.0.12/kensaku-cli-windows-x86_64.exe"
        Sha256 = "517e32fc11e9ca61112866dedc499b28bb4b34f8f8a1df2cc2b092bed4cf2847"
        Out  = "$dest\kensaku-cli.exe"
    },
    @{
        Name = "onnxruntime-win-x64-1.31.0.zip"
        Url  = "https://github.com/microsoft/onnxruntime/releases/download/v1.31.0/onnxruntime-win-x64-1.31.0.zip"
        Sha256 = "3958d8a44984160692c1b4ffd0de3cb48f8c39f9d34bb31e433db06e30b82195"
        Out  = "$dest\onnxruntime-win-x64-1.31.0.zip"
    }
)

foreach ($item in $downloads) {
    Write-Host "Downloading $($item.Name)..."
    curl.exe -fL --retry 3 -o $item.Out $item.Url
    $actual = (Get-FileHash -Path $item.Out -Algorithm SHA256).Hash.ToLower()
    if ($actual -ne $item.Sha256) {
        Remove-Item -Force $item.Out -ErrorAction SilentlyContinue
        throw "SHA-256 mismatch for $($item.Name): expected $($item.Sha256), got $actual"
    }
    Write-Host "Verified SHA-256 for $($item.Name): $actual"
}

Write-Host "Extracting kensaku-portable-1.0.12-x64.zip..."
Expand-Archive -Path "$dest\kensaku-portable-1.0.12-x64.zip" -DestinationPath $dest -Force
Remove-Item -Force "$dest\kensaku-portable-1.0.12-x64.zip"

Write-Host "Extracting onnxruntime.dll v1.31.0..."
Expand-Archive -Path "$dest\onnxruntime-win-x64-1.31.0.zip" -DestinationPath "$dest\ort-tmp" -Force
Copy-Item -Force "$dest\ort-tmp\onnxruntime-win-x64-1.31.0\lib\onnxruntime.dll" "$dest\onnxruntime.dll"
Remove-Item -Recurse -Force "$dest\ort-tmp"
Remove-Item -Force "$dest\onnxruntime-win-x64-1.31.0.zip"

Write-Host "Verifying installed binaries..."
Get-ChildItem -Path $dest | Select-Object Name, Length
& "$dest\kensaku-cli.exe" --help
