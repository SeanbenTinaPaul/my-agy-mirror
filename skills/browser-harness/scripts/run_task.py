"""
Browser-Harness Safe Task Runner
Enforces zero telemetry, verifies CDP connection on 127.0.0.1:9333,
and executes browser automation tasks on the isolated agent profile.
Supports Tier 1 deterministic browser-harness and Tier 2 browser-use visual fallback.
"""

import os
import sys
import json
import urllib.request
import argparse
import subprocess
from contextlib import nullcontext

DEFAULT_PORT = 9333

# Enforce privacy before importing any browser modules
os.environ["ANONYMIZED_TELEMETRY"] = "false"
os.environ["BROWSER_USE_TELEMETRY"] = "false"

def check_cdp_status(port: int = DEFAULT_PORT):
    """Verify that Agent Chrome is running on the specified port."""
    cdp_version_url = f"http://127.0.0.1:{port}/json/version"
    try:
        req = urllib.request.Request(cdp_version_url, headers={"User-Agent": "AgentTaskRunner"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"[+] Connected to Chrome: {data.get('Browser', 'Unknown')}")
            print(f"[+] WebSocket Debugger URL: {data.get('webSocketDebuggerUrl', '')}")
            return True
    except Exception as e:
        print(f"[!] Could not connect to Chrome on port {port}: {e}")
        print("[i] Please launch the browser first by running:")
        print("    cmd.exe /c \"C:\\Users\\USER\\.gemini\\config\\skills\\browser-harness\\scripts\\launch_agent_chrome.bat\"")
        return False

def list_open_tabs(port: int = DEFAULT_PORT):
    """List open pages in the Agent Chrome instance."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/json/list", headers={"User-Agent": "AgentTaskRunner"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            tabs = json.loads(resp.read().decode("utf-8"))
            print(f"\n[*] Active Tabs in Agent Chrome ({len(tabs)} open):")
            for idx, tab in enumerate(tabs, 1):
                if tab.get("type") == "page":
                    print(f"    [{idx}] {tab.get('title', 'Untitled')} -> {tab.get('url', '')}")
            return tabs
    except Exception as e:
        print(f"[!] Error fetching tabs: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Safe Agent Chrome Task Runner")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"CDP Port (default: {DEFAULT_PORT})")
    parser.add_argument("--status", action="store_true", help="Check CDP connection and list open tabs")
    parser.add_argument("--url", type=str, help="Navigate or interact with a specific URL")
    parser.add_argument("--vision", type=str, help="Delegate task to Tier 2 browser-use visual agent (Set-of-Marks)")
    parser.add_argument("--local", action="store_true", help="When using --vision, force local Ollama VLM only")
    parser.add_argument("--darkside", action="store_true", help="Move browser offscreen (-32000, -32000) during run, fallback to (0,0) when finished")
    parser.add_argument("--whiteside", action="store_true", help="Stay on usual (0,0) visible position for live inspection ('whiteside')")
    args = parser.parse_args()

    os.environ["BU_CDP_URL"] = f"http://127.0.0.1:{args.port}"

    print("=======================================================")
    print(" Agent Browser Runner (Privacy Hardened)")
    print("=======================================================")
    print("[*] Privacy: Telemetry disabled (ANONYMIZED_TELEMETRY=false)")
    print(f"[*] Target Endpoint: {os.environ['BU_CDP_URL']}")

    if not check_cdp_status(args.port):
        sys.exit(1)

    tabs = list_open_tabs(args.port)

    # Establish window positioning context if requested (darkside vs whiteside)
    window_ctx = nullcontext()
    if sys.platform == "win32":
        try:
            from browser_harness import windows
            if args.darkside:
                window_ctx = windows.darkside_scope()
            elif args.whiteside:
                window_ctx = windows.whiteside_scope()
        except Exception as e:
            print(f"[!] Warning: Unable to activate window mode: {e}")

    with window_ctx:
        # Tier 2: Delegate to visual agent if requested
        if args.vision:
            print(f"\n[*] Delegating to Tier 2 visual fallback (browser-use)...")
            venv_python = r"E:\tools\browser-use\.venv\Scripts\python.exe"
            script_path = os.path.join(os.path.dirname(__file__), "run_vision_fallback.py")
            cmd = [venv_python, script_path, "--task", args.vision, "--port", str(args.port)]
            if args.local:
                cmd.append("--local")
            sys.exit(subprocess.call(cmd))

        if args.url:
            print(f"\n[*] Target URL requested: {args.url}")
            try:
                import browser_harness
                print("[*] browser_harness module loaded. Executing task...")
            except ImportError:
                print("[i] Note: browser-harness CLI / package can now attach to this session.")
                print(f"    Run: browser-harness (or pipe commands via stdin)")

if __name__ == "__main__":
    main()
