# Social Life - Profile & Handle Checker

A fast, curated username enumeration and digital footprint checker powered by `sherlock-project` (v0.16.2). Configured strictly on drive `E:` to protect system drive `C:` capacity.

---

## Quick Usage

Open PowerShell and navigate to `E:\tools\sherlock`:

```powershell
cd E:\tools\sherlock

# 1. Check a username against curated social networks (Fast: ~3-5 seconds)
.\check_social.ps1 your_handle

# 2. Check multiple usernames simultaneously
.\check_social.ps1 handle1 handle2 handle3

# 3. Export structured CSV report
.\check_social.ps1 your_handle --csv

# 4. Check all 480+ supported sites (Full OSINT scan)
.\check_social.ps1 your_handle --all

# 5. Route through a proxy (e.g. SOCKS5)
.\check_social.ps1 your_handle --proxy socks5://127.0.0.1:1080
```

---

## Curated Platforms in the "Social Life" Preset

By default, `check_social` targets the most relevant personal, social, and professional networks instead of blasting 480+ niche or dead sites:

- **Social & Community:** Bluesky, Instagram, Threads, Reddit, TikTok, Twitter/X, Telegram
- **Content & Media:** YouTube, Spotify, Substack, Medium
- **Developer & Tech:** GitHub, GitLab, Hugging Face
- **Identity & Career:** LinkedIn, Linktree

---

## Directory Layout

- `.venv/` - Isolated Python 3.12 virtual environment (installed with `uv`)
- `check_social.py` - Core CLI runner with curated presets
- `check_social.ps1` - PowerShell runner shortcut
- `reports/` - Output directory where scan results and reports are automatically saved

---

## OpSec & Safety Recommendations

1. **Avoid `--browse` with `--all`**: Sherlock opens browser tabs for every match. On common usernames, this can launch dozens of tabs at once.
2. **Residential IP Visibility**: If checking sensitive usernames or conducting research, use `--proxy` or a VPN to prevent logging your residential IP on external servers.
3. **WAF Awareness**: Some sites behind strict Cloudflare WAF protections may occasionally trigger false positives. Verify important finds directly.
