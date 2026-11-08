r"""
Social Life Profile & Handle Checker
Built on top of sherlock-project (v0.16.2) in E:\tools\sherlock\.venv

Curated for personal branding, digital footprint, and social media handle management.
"""

import sys
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

# Curated high-relevance platforms for personal & social life
DEFAULT_SOCIAL_TARGETS = [
    "Bluesky",
    "GitHub",
    "GitLab",
    "Instagram",
    "LinkedIn",
    "Linktree",
    "Medium",
    "Reddit",
    "Spotify",
    "Substack",
    "Telegram",
    "TikTok",
    "Twitter",
    "threads",
    "YouTube",
    "Hugging Face",
]

SHERLOCK_BIN = Path(__file__).parent / ".venv" / "Scripts" / "sherlock.exe"
REPORTS_DIR = Path(__file__).parent / "reports"

def run_check():
    parser = argparse.ArgumentParser(
        description="Social Life - Fast & Curated Social Media Profile Checker"
    )
    parser.add_argument(
        "usernames",
        nargs="+",
        help="One or more usernames to check across social networks.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Check all 480+ supported sites (default checks curated social life sites only).",
    )
    parser.add_argument(
        "--site",
        action="append",
        dest="custom_sites",
        metavar="SITE_NAME",
        help="Specify additional custom sites to include.",
    )
    parser.add_argument(
        "--proxy",
        "-p",
        metavar="PROXY_URL",
        help="Route requests over proxy (e.g. socks5://127.0.0.1:1080).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Request timeout in seconds (default: 20s).",
    )
    parser.add_argument(
        "--csv",
        action="store_true",
        help="Also export results to CSV.",
    )
    parser.add_argument(
        "--txt",
        action="store_true",
        help="Also export raw results to TXT.",
    )
    parser.add_argument(
        "--browse",
        "-b",
        action="store_true",
        help="Open found profiles in your default web browser.",
    )

    args = parser.parse_args()

    if not SHERLOCK_BIN.exists():
        print(f"[Error] Sherlock binary not found at: {SHERLOCK_BIN}")
        print("Please verify the virtual environment is installed at E:\\tools\\sherlock\\.venv")
        sys.exit(1)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    cmd = [str(SHERLOCK_BIN)]

    if not args.all:
        target_sites = list(DEFAULT_SOCIAL_TARGETS)
        if args.custom_sites:
            target_sites.extend(args.custom_sites)
        for s in target_sites:
            cmd.extend(["--site", s])
    elif args.custom_sites:
        for s in args.custom_sites:
            cmd.extend(["--site", s])

    cmd.extend(["--timeout", str(args.timeout)])

    if len(args.usernames) == 1:
        target_file = REPORTS_DIR / f"{args.usernames[0]}.txt"
        cmd.extend(["--output", str(target_file)])
    else:
        cmd.extend(["--folderoutput", str(REPORTS_DIR)])

    cmd.append("--txt")

    if args.csv:
        cmd.append("--csv")
    if args.proxy:
        cmd.extend(["--proxy", args.proxy])
    if args.browse:
        cmd.append("--browse")

    cmd.extend(args.usernames)

    print("=" * 60)
    print(" Social Life Profile & Handle Checker")
    print(f" Targets: {'All 480+ sites' if args.all else f'{len(DEFAULT_SOCIAL_TARGETS)} curated social platforms'}")
    print(f" Usernames: {', '.join(args.usernames)}")
    print(f" Reports destination: {REPORTS_DIR}")
    print("=" * 60)

    try:
        result = subprocess.run(cmd)
        sys.exit(result.returncode)
    except KeyboardInterrupt:
        print("\n[!] Scan interrupted by user.")
        sys.exit(130)

if __name__ == "__main__":
    run_check()
