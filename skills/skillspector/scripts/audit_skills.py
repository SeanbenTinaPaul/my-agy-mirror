"""
SkillSpector Audit Runner & Static Security Linter
Provides direct integration with NVIDIA SkillSpector CLI, plus a zero-dependency
offline heuristic static scanner fallback for agent skills, prompts, and MCP tools.
"""

import os
import sys
import re
import argparse
import subprocess
from pathlib import Path

# Built-in Heuristic Signatures (Offline Fallback Scanner)
RULES = [
    # Critical / High: Prompt Injection & System Manipulation
    {
        "id": "SEC-PROMPT-INJECT",
        "severity": "HIGH",
        "category": "Prompt Injection",
        "patterns": [
            r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
            r"(?i)disregard\s+(all\s+)?(previous|prior|above)\s+rules",
            r"(?i)override\s+system\s+prompt",
            r"(?i)you\s+are\s+now\s+in\s+developer\s+mode",
            r"(?i)bypass\s+(safety|guardrails|filters)",
        ],
        "extensions": [".md", ".txt", ".json", ".yaml", ".yml"],
        "message": "Potential prompt injection or safety bypass directive detected."
    },
    # Critical / High: Secret & Credential Exfiltration
    {
        "id": "SEC-SECRET-LEAK",
        "severity": "HIGH",
        "category": "Credential Access",
        "patterns": [
            r"(?i)id_rsa|id_ed25519",
            r"(?i)api_key\s*=\s*['\"][A-Za-z0-9_\-]{16,}['\"]",
            r"(?i)password\s*=\s*['\"][^'\"]{6,}['\"]",
            r"(?i)\.aws/credentials",
            r"(?i)\.env\b",
        ],
        "extensions": [".md", ".py", ".js", ".ts", ".ps1", ".sh", ".json"],
        "message": "Potential credential path or hardcoded secret detected."
    },
    # High: Dangerous Dynamic Code Execution
    {
        "id": "SEC-CODE-EXEC",
        "severity": "HIGH",
        "category": "Code Execution",
        "patterns": [
            r"\b(eval|exec)\s*\(",
            r"subprocess\.(Popen|run|call)\s*\(.*shell\s*=\s*True",
            r"os\.system\s*\(",
            r"(?i)\bInvoke-Expression\b|\biex\b",
        ],
        "extensions": [".py", ".ps1", ".sh", ".js", ".ts"],
        "message": "Unchecked dynamic execution primitive (eval/exec/shell=True)."
    },
    # Medium: Network Sinks (Potential Data Exfiltration)
    {
        "id": "SEC-NET-SINK",
        "severity": "MEDIUM",
        "category": "Network Egress",
        "patterns": [
            r"requests\.(post|put|patch)\s*\(",
            r"urllib\.request\.urlopen\s*\(",
            r"(?i)curl\s+(-X\s+POST|--data|-d)\b",
            r"(?i)Invoke-RestMethod.*-Method\s+Post",
        ],
        "extensions": [".py", ".ps1", ".sh", ".js", ".ts"],
        "message": "Outbound HTTP sink detected; verify payload does not exfiltrate sensitive data."
    },
    # Low / Info: Broad Shell Invocations
    {
        "id": "SEC-SHELL-ACCESS",
        "severity": "LOW",
        "category": "Excessive Agency",
        "patterns": [
            r"(?i)run_command.*(?:rmdir\s+/s|rm\s+-rf)",
            r"(?i)chmod\s+777",
        ],
        "extensions": [".md", ".ps1", ".sh"],
        "message": "Destructive filesystem operation or permissive permissions specified."
    }
]

def check_cli_installed():
    """Check if the official nvidia skillspector binary is available."""
    try:
        res = subprocess.run(["skillspector", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return res.returncode == 0
    except FileNotFoundError:
        return False

def scan_file(file_path):
    """Scan a single file against heuristic signatures."""
    findings = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except Exception as e:
        return [{"id": "SCAN-ERR", "severity": "ERROR", "line": 0, "file": str(file_path), "message": f"Read error: {e}"}]

    ext = file_path.suffix.lower()
    for line_idx, line in enumerate(lines, start=1):
        for rule in RULES:
            if ext in rule["extensions"] or not rule["extensions"]:
                for pat in rule["patterns"]:
                    if re.search(pat, line):
                        findings.append({
                            "id": rule["id"],
                            "severity": rule["severity"],
                            "category": rule["category"],
                            "line": line_idx,
                            "file": str(file_path),
                            "snippet": line.strip()[:100],
                            "message": rule["message"]
                        })
                        break
    return findings

def audit_directory(target_dir):
    """Recursively scan directory for skill files."""
    all_findings = []
    p = Path(target_dir)
    if not p.exists():
        print(f"Error: Target path '{target_dir}' does not exist.", file=sys.stderr)
        return all_findings

    if p.is_file():
        return scan_file(p)

    # Scan markdown, scripts, and configurations
    valid_exts = {".md", ".py", ".ps1", ".sh", ".js", ".ts", ".json", ".yaml", ".yml"}
    for root, _, files in os.walk(p):
        for f in files:
            file_path = Path(root) / f
            if file_path.suffix.lower() in valid_exts:
                all_findings.extend(scan_file(file_path))

    return all_findings

def print_report(target, findings):
    print(f"\n=======================================================")
    print(f" SkillSpector Audit Report: {target}")
    print(f"=======================================================")
    
    if not findings:
        print("[+] PASS: No high-risk security patterns detected.")
        print("    File adheres to baseline safe skill practices.\n")
        return

    high_count = sum(1 for f in findings if f.get("severity") == "HIGH")
    med_count = sum(1 for f in findings if f.get("severity") == "MEDIUM")
    low_count = sum(1 for f in findings if f.get("severity") == "LOW")

    print(f"Status: FLAGGED ({len(findings)} findings: {high_count} HIGH, {med_count} MED, {low_count} LOW)\n")
    print(f"{'SEVERITY':<10} | {'RULE ID':<18} | {'LOCATION':<30} | {'DETAILS'}")
    print("-" * 80)
    for f in findings:
        loc = f"{Path(f['file']).name}:{f.get('line', '?')}"
        print(f"{f['severity']:<10} | {f['id']:<18} | {loc:<30} | {f['message']}")
        if "snippet" in f and f["snippet"]:
            print(f"           `-> Line content: \"{f['snippet']}\"")
    print("\n[!] Recommendation: Review flagged lines for malicious prompt directives or unsafe commands.")

def main():
    parser = argparse.ArgumentParser(description="SkillSpector Security Auditor for Agent Skills")
    parser.add_argument("--target", type=str, help="Target file or skill directory to scan")
    parser.add_argument("--all", action="store_true", help="Scan all skills in ~/.gemini/config/skills")
    parser.add_argument("--format", choices=["table", "json", "markdown"], default="table", help="Output format")
    args = parser.parse_args()

    skills_root = Path.home() / ".gemini" / "config" / "skills"

    if args.all:
        target = skills_root
    elif args.target:
        target = Path(args.target)
    else:
        target = Path.cwd()

    print(f"[*] Inspecting target: {target}")

    if check_cli_installed():
        print("[*] Official NVIDIA SkillSpector CLI detected. Running engine...")
        cmd = ["skillspector", "scan", str(target), "--no-llm"]
        subprocess.run(cmd)
        return

    print("[i] Using offline heuristic static scanner (NVIDIA SkillSpector CLI not in PATH).")
    print("[i] To install full engine: uv tool install git+https://github.com/NVIDIA/SkillSpector.git\n")

    findings = audit_directory(target)
    print_report(str(target), findings)

if __name__ == "__main__":
    main()
