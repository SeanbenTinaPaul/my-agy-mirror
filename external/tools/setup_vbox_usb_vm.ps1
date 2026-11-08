<#
.SYNOPSIS
    Automated Setup & Hardening Script for USB Forensics Airgap VirtualBox VM.
.DESCRIPTION
    1. Sets global VirtualBox machine folder to E:\VirtualBox VMs (preserves C: drive).
    2. Installs the Oracle Extension Pack (for USB 2.0 / 3.0 xHCI support).
    3. Builds and configures the 'USB-Forensics-Airgap' Linux Live VM.
    4. Enforces full airgap isolation (no network, disabled clipboard/drag&drop, no shared folders).
    5. Configures xHCI USB 3.0 controller with automatic USB capture filter.
#>
param(
    [string]$VmName = "USB-Forensics-Airgap",
    [string]$IsoPath = "E:\Download_installers\alpine-standard-3.24.3-x86_64.iso",
    [string]$ExtPackPath = "E:\Download_installers\Oracle_VirtualBox_Extension_Pack-7.2.22.vbox-extpack",
    [string]$VmFolder = "E:\VirtualBox VMs"
)

# 1. Locate VBoxManage
$candidatePaths = @(
    "E:\tools\VirtualBox\VBoxManage.exe",
    "E:\Program Files\Oracle\VirtualBox\VBoxManage.exe",
    "C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
)

$VBoxManage = $null
foreach ($p in $candidatePaths) {
    if (Test-Path $p) {
        $VBoxManage = $p
        break
    }
}

if (-not $VBoxManage) {
    $found = Get-Command VBoxManage.exe -ErrorAction SilentlyContinue
    if ($found) { $VBoxManage = $found.Source }
}

if (-not (Test-Path $VBoxManage)) {
    Write-Error "VBoxManage.exe not found! Please ensure VirtualBox has been installed first."
    exit 1
}

Write-Host "[+] Found VBoxManage at: $VBoxManage" -ForegroundColor Green

# 2. Enforce Disk Storage Rule: Set Machine Folder to Drive E:
Write-Host "[+] Setting default VM storage directory to: $VmFolder"
New-Item -Path $VmFolder -ItemType Directory -Force | Out-Null
& $VBoxManage setproperty defaultmachinefolder $VmFolder

# 3. Install Extension Pack (required for USB 2.0/3.0 passthrough & filters)
if (Test-Path $ExtPackPath) {
    Write-Host "[+] Installing Oracle Extension Pack from $ExtPackPath..."
    $licenseHash = "eb31505e56e9b4d0fbca139104da41ac6f6b98f8e78968bdf01b1f3da3c4f9ae"
    & $VBoxManage extpack install --replace "--accept-license=$licenseHash" "$ExtPackPath"
}

# 4. Remove existing VM with same name if user is re-running
$existing = & $VBoxManage list vms | Select-String "`"$VmName`""
if ($existing) {
    Write-Host "[*] Unregistering previous '$VmName' VM..."
    & $VBoxManage unregistervm "$VmName" --delete
}

# 5. Create and Register the VM
Write-Host "[+] Creating '$VmName' (Linux_64)..."
& $VBoxManage createvm --name "$VmName" --ostype "Linux_64" --register

# 6. Apply Hardening Configuration (Airgap & USB Passthrough)
Write-Host "[+] Applying security isolation policies..."
& $VBoxManage modifyvm "$VmName" `
    --memory 2048 `
    --cpus 2 `
    --nic1 none `
    --clipboard-mode disabled `
    --draganddrop disabled `
    --usbohci off `
    --usbehci off `
    --usbxhci on `
    --boot1 dvd `
    --boot2 none `
    --boot3 none `
    --boot4 none

# 7. Attach Storage Controller & Live ISO
Write-Host "[+] Attaching Live Forensics ISO: $IsoPath"
& $VBoxManage storagectl "$VmName" --name "IDE Controller" --add ide
if (Test-Path $IsoPath) {
    & $VBoxManage storageattach "$VmName" --storagectl "IDE Controller" --port 0 --device 0 --type dvddrive --medium "$IsoPath"
} else {
    Write-Warning "ISO not found at $IsoPath. You can attach an ISO later in VM Settings."
}

# 8. Configure Catch-All Auto-Capture USB Filter
Write-Host "[+] Configuring automatic USB hardware capture filter..."
& $VBoxManage usbfilter add 0 --target "$VmName" --name "Auto-Capture-All-USBs" --action hold

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host " [SUCCESS] '$VmName' is fully configured and ready!" -ForegroundColor Green
Write-Host " - Storage: $VmFolder (C: drive preserved)"
Write-Host " - Network: Disconnected (Airgap)"
Write-Host " - Clipboard / Drag'n'Drop: Disabled"
Write-Host " - USB Controller: USB 3.0 xHCI with Auto-Capture Filter"
Write-Host "========================================================`n"
