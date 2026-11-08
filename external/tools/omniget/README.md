# OmniGet Tool Mirror

- **Tool:** OmniGet (Universal Media Downloader & MCP Server)
- **Repo:** https://github.com/OpenSelena/omniget
- **Version:** v0.15.0
- **Primary Rig Location:** `<Drive>:\tools\omniget\`
  - Lenovo Laptop: `E:\tools\omniget\`
  - Desktop Workstation: `D:\tools\omniget\`

## Files
- `omniget.exe`: Desktop GUI binary (v0.15.0)
- `omniget-cli.exe`: CLI binary (v0.15.0)
- `portable.txt`: Zero-byte marker file ensuring all dependencies (`yt-dlp`, `ffmpeg`, databases, cookies, caches) reside in `data/` next to the executable, avoiding drive `C:` exhaustion.

## Quick CLI Execution
```powershell
& "<Drive>:\tools\omniget\omniget-cli.exe" info "https://www.youtube.com/watch?v=VIDEO_ID"
& "<Drive>:\tools\omniget\omniget-cli.exe" download "https://www.youtube.com/watch?v=VIDEO_ID" -q 1080 -o "<Drive>:\Downloads"
```
