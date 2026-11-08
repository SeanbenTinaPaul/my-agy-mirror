#!/usr/bin/env python3
"""
RepoGuard - Zero-Token Offline Malware & Supply Chain Auditor
Scans repositories, archives, and directories for:
1. Malicious package install hooks (npm preinstall/postinstall, setup.py droppers)
2. Hidden or unexpected binaries (.exe, .dll, .bat, .vbs, .ps1, .hta)
3. Known remote dropper patterns (curl, Invoke-WebRequest, certutil, bitsadmin)
4. Obfuscated / base64 payloads
5. Automatic Sigcheck + VirusTotal lookup for discovered binaries
"""

import sys
import os
import json
import re
import subprocess
from pathlib import Path

SUSPICIOUS_SCRIPT_HOOKS = ["preinstall", "install", "postinstall", "prepublish", "prepare"]
DANGEROUS_COMMAND_PATTERNS = [
    r"(?i)\b(curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b",
    r"(?i)\b(certutil|bitsadmin|mshta|rundll32|regsvr32|cscript|wscript)\b",
    r"(?i)\b(powershell|pwsh|cmd\.exe)\b.*(-enc|-encodedcommand|downloadstring|downloadfile)",
    r"(?i)eval\s*\(\s*(buffer\.from|atob|base64)",
    r"(?i)\b(bash|sh)\s+-i\b",
    r"(?i)\b(nc|ncat|netcat)\b.*-e",
    r"(?i)https?://[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}",  # Raw IP URLs
]

BINARY_EXTENSIONS = {".exe", ".dll", ".sys", ".scr", ".com", ".pif"}
SCRIPT_EXTENSIONS = {".vbs", ".vbe", ".hta", ".wsf", ".wsh", ".ps1", ".bat", ".cmd"}

def scan_package_json(filepath):
    findings = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        scripts = data.get("scripts", {})
        for hook in SUSPICIOUS_SCRIPT_HOOKS:
            if hook in scripts:
                cmd = str(scripts[hook])
                findings.append({
                    "severity": "HIGH",
                    "category": "NPM-LIFECYCLE-HOOK",
                    "file": str(filepath),
                    "details": f"Lifecycle script '{hook}' will execute automatically on install: '{cmd}'"
                })
                for pat in DANGEROUS_COMMAND_PATTERNS:
                    if re.search(pat, cmd):
                        findings.append({
                            "severity": "CRITICAL",
                            "category": "DROPPER-PATTERN-IN-HOOK",
                            "file": str(filepath),
                            "details": f"Dangerous command pattern matched in '{hook}': '{cmd}'"
                        })
    except Exception as e:
        findings.append({"severity": "LOW", "category": "PARSE-ERROR", "file": str(filepath), "details": str(e)})
    return findings

def scan_python_setup(filepath):
    findings = []
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        patterns = [
            (r"(?i)\bos\.system\s*\(", "Execution via os.system"),
            (r"(?i)\bsubprocess\.(Popen|run|call|check_output)\s*\(", "Subprocess execution call"),
            (r"(?i)\burllib\.request\.urlopen\s*\(", "Remote network connection during setup"),
            (r"(?i)\bbase64\.b64decode\s*\(", "Base64 payload decoding during setup"),
            (r"(?i)\bexec\s*\(\s*base64", "Direct execution of decoded base64 payload"),
        ]
        for pat, desc in patterns:
            for match in re.finditer(pat, content):
                line_no = content[:match.start()].count("\n") + 1
                findings.append({
                    "severity": "HIGH",
                    "category": "PYTHON-SETUP-EXEC",
                    "file": f"{filepath}:{line_no}",
                    "details": desc
                })
    except Exception as e:
        pass
    return findings

def scan_file_for_droppers(filepath):
    findings = []
    try:
        # Skip large files > 2MB for text scanning
        if filepath.stat().st_size > 2 * 1024 * 1024:
            return findings
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line_no, line in enumerate(f, 1):
                if len(line) > 500:
                    # Check for large obfuscated base64 blobs
                    if re.search(r"[A-Za-z0-9+/]{200,}={0,2}", line):
                        findings.append({
                            "severity": "MEDIUM",
                            "category": "SUSPICIOUS-BASE64-BLOB",
                            "file": f"{filepath}:{line_no}",
                            "details": f"High-length base64 blob detected (length: {len(line.strip())})"
                        })
                for pat in DANGEROUS_COMMAND_PATTERNS:
                    if re.search(pat, line):
                        findings.append({
                            "severity": "HIGH",
                            "category": "REMOTE-EXEC-PATTERN",
                            "file": f"{filepath}:{line_no}",
                            "details": f"Suspicious remote execution directive: {line.strip()[:100]}"
                        })
                        break
    except Exception:
        pass
    return findings

def inspect_binary_with_sigcheck(binary_path):
    sigcheck_path = Path("E:/tools/sysinternals/sigcheck.exe")
    if not sigcheck_path.exists():
        return None
    try:
        res = subprocess.run(
            [str(sigcheck_path), "-nobanner", "-accepteula", "-utf8", "-v", str(binary_path)],
            capture_output=True,
            timeout=15
        )
        # Handle UTF-8 or UTF-16 encoding with fallback
        try:
            raw = res.stdout.decode("utf-8")
        except UnicodeDecodeError:
            raw = res.stdout.decode("utf-16", errors="ignore")
        # Strip null bytes if wide-character string leaked
        cleaned = raw.replace("\x00", "")
        return cleaned
    except Exception:
        return None

def audit_directory(target_path):
    target = Path(target_path).resolve()
    if not target.exists():
        print(f"[!] Target path does not exist: {target}")
        sys.exit(1)

    print(f"[*] Auditing target: {target}")
    all_findings = []
    binaries_found = []

    if target.is_file():
        files_to_scan = [target]
    else:
        files_to_scan = [p for p in target.rglob("*") if p.is_file() and ".git" not in p.parts]

    for p in files_to_scan:
        ext = p.suffix.lower()
        if p.name == "package.json":
            all_findings.extend(scan_package_json(p))
        elif p.name in ["setup.py", "setup.cfg"]:
            all_findings.extend(scan_python_setup(p))
        
        if ext in BINARY_EXTENSIONS:
            binaries_found.append(p)
            all_findings.append({
                "severity": "HIGH",
                "category": "COMPILED-BINARY-DETECTED",
                "file": str(p),
                "details": f"Compiled executable artifact detected: {p.name}"
            })
        elif ext in SCRIPT_EXTENSIONS:
            all_findings.append({
                "severity": "MEDIUM",
                "category": "STANDALONE-SCRIPT-DETECTED",
                "file": str(p),
                "details": f"Executable script payload file: {p.name}"
            })
            all_findings.extend(scan_file_for_droppers(p))
        elif ext in [".js", ".ts", ".py", ".sh", ".bash"]:
            all_findings.extend(scan_file_for_droppers(p))

    # Print Report
    print("\n" + "=" * 70)
    print(f" RepoGuard Audit Report: {target.name}")
    print("=" * 70)

    if not all_findings:
        print("[+] CLEAN: No malicious install hooks, droppers, or unexpected binaries found.")
    else:
        critical_count = sum(1 for f in all_findings if f["severity"] == "CRITICAL")
        high_count = sum(1 for f in all_findings if f["severity"] == "HIGH")
        med_count = sum(1 for f in all_findings if f["severity"] == "MEDIUM")
        print(f"Status: FLAGGED ({len(all_findings)} findings: {critical_count} CRITICAL, {high_count} HIGH, {med_count} MED)\n")
        print(f"{'SEVERITY':<10} | {'CATEGORY':<25} | {'LOCATION':<30} | DETAILS")
        print("-" * 90)
        for f in all_findings:
            loc = Path(f['file']).name if len(f['file']) > 30 else f['file']
            print(f"{f['severity']:<10} | {f['category']:<25} | {loc:<30} | {f['details'][:60]}")

    # Inspect binaries with Sigcheck
    if binaries_found:
        print("\n" + "-" * 70)
        print(" [*] Authenticode & VirusTotal Inspection for Discovered Binaries:")
        print("-" * 70)
        for b in binaries_found:
            print(f"\n>> Scanning: {b.name}")
            out = inspect_binary_with_sigcheck(b)
            if out:
                for line in out.strip().split("\n"):
                    if any(k in line for k in ["Verified:", "Publisher:", "VT detection:", "VT link:"]):
                        print("   " + line.strip())
            else:
                print("   (Sigcheck inspection unavailable)")

    print("\n[+] Audit finished.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: repo-guard <path-to-repo-or-file>")
        sys.exit(1)
    audit_directory(sys.argv[1])
