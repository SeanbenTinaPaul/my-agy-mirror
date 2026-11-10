# OmniGet Lightweight Runner & Sync Recipe

- **Tool:** OmniGet (Universal Media Downloader & MCP Server)
- **Repo:** https://github.com/OpenSelena/omniget
- **Target Location:** `<Drive>:\tools\omniget\`
  - Rig 1 (Lenovo Laptop): `E:\tools\omniget\`
  - Rig 2 (Desktop Workstation): `D:\tools\omniget\`

## Files in Mirror
- `run_omniget.ps1`: Dynamic drive-letter path resolver that executes `omniget-cli.exe` without hardcoding drive letters.
- `install_omniget.ps1`: On-demand bootstrap script that downloads the prebuilt portable GUI binary and CLI from GitHub Releases to `<Drive>:\tools\omniget\` and creates `portable.txt`.
- `README.md`: This reference documentation.

> [!NOTE]
> Heavy binaries (`omniget.exe`, `omniget-cli.exe`, `yt-dlp`, `ffmpeg`) and runtime databases/caches are **not tracked in git**. They are downloaded directly into `<Drive>:\tools\omniget\` to protect git repo size and prevent multi-rig database conflicts.

## Usage

### On a New Rig (e.g. Desktop Workstation `D:`):
Run the bootstrap script once:
```powershell
powershell -ExecutionPolicy Bypass -File .\install_omniget.ps1
```

### Running CLI via the Runner:
```powershell
# Probe video info
.\run_omniget.ps1 info "https://www.youtube.com/watch?v=VIDEO_ID"

# Download video (1080p)
.\run_omniget.ps1 download "https://www.youtube.com/watch?v=VIDEO_ID" -q 1080 -o "<Drive>:\Downloads"
```
