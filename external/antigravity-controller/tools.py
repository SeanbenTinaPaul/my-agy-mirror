"""Domain-specific automation tools for the Antigravity Automation Controller."""

import os
import shutil
import subprocess
import datetime
from pathlib import Path
from typing import Optional, Dict, Any
import httpx


def system_status() -> Dict[str, Any]:
    """Inspects machine health and disk space on available drives (C:, D:, E:).

    Returns:
        Dictionary containing disk free space in GB for all mounted drives.
    """
    disks = {}
    for drive in ["C:\\", "D:\\", "E:\\"]:
        if Path(drive).exists():
            try:
                total, used, free = shutil.disk_usage(drive)
                disks[drive] = {
                    "total_gb": round(total / (1024**3), 2),
                    "used_gb": round(used / (1024**3), 2),
                    "free_gb": round(free / (1024**3), 2),
                    "percent_free": round((free / total) * 100, 1),
                }
            except Exception as e:
                disks[drive] = {"error": str(e)}

    return {
        "timestamp": datetime.datetime.now().isoformat(),
        "disks": disks,
    }


def http_dispatch(
    method: str,
    url: str,
    headers: Optional[Dict[str, str]] = None,
    json_data: Optional[Dict[str, Any]] = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    """Sends an HTTP request to dispatch an automation webhook or query an external API.

    Args:
        method: HTTP method ('GET', 'POST', 'PUT', 'DELETE', etc.)
        url: Target URL endpoint
        headers: Optional dictionary of HTTP headers
        json_data: Optional JSON payload for POST/PUT requests
        timeout: Request timeout in seconds (default 30)

    Returns:
        Dictionary with status_code, response body (or JSON), and execution status.
    """
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(
                method=method.upper(),
                url=url,
                headers=headers or {},
                json=json_data,
            )
            try:
                data = resp.json()
            except Exception:
                data = resp.text[:1000]

            return {
                "status_code": resp.status_code,
                "success": resp.is_success,
                "data": data,
            }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def execute_powershell_script(
    script_path: str,
    arguments: str = "",
    timeout: int = 120,
) -> Dict[str, Any]:
    """Executes a PowerShell (.ps1) script with arguments and captures stdout/stderr.

    Args:
        script_path: Absolute or relative path to the .ps1 script
        arguments: Space-separated command arguments to pass to the script
        timeout: Maximum seconds to wait before terminating (default 120)

    Returns:
        Dictionary containing exit_code, stdout, stderr, and execution success.
    """
    path = Path(script_path)
    if not path.exists():
        return {"success": False, "error": f"Script not found at: {script_path}"}

    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)]
    if arguments:
        cmd.extend(arguments.split())

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "success": result.returncode == 0,
            "exit_code": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": f"Execution timed out after {timeout} seconds"}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def write_audit_log(event: str, details: str, log_dir: Optional[str] = None) -> str:
    """Appends an event entry to the controller's persistent audit log.

    Args:
        event: Short event title or identifier
        details: Detailed description or structured outcome
        log_dir: Directory to save the audit log (defaults to E:\\antigravity-sdk-python\\logs)

    Returns:
        Confirmation message with timestamp.
    """
    target_dir = Path(log_dir or r"E:\antigravity-controller\logs")
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / "automation_audit.log"

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"[{timestamp}] [{event.upper()}] {details}\n"

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(entry)

    return f"Logged at {timestamp} to {log_file}"
