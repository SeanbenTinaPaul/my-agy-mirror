"""Sample automation recipe: Generate a disk usage & hygiene report."""

import asyncio
import json
import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from controller import AutomationController
from config import ControllerConfig
from tools import system_status, write_audit_log


def run_direct_health_check():
    """Demonstrates running automation tools directly without LLM overhead."""
    print("Running direct machine disk inspection...")
    status = system_status()
    print(json.dumps(status, indent=2))

    log_result = write_audit_log(
        event="DISK_CHECK",
        details=f"Disks inspected: {list(status['disks'].keys())}",
    )
    print(f"Audit log status: {log_result}")


async def run_agentic_automation():
    """Demonstrates running an agentic automation task using the controller."""
    controller = AutomationController(
        ControllerConfig(
            mode="autonomous",
        )
    )

    task = (
        "Check system status using system_status tool. "
        "Summarize available disk space across drives C:, D:, and E:. "
        "Log the result using write_audit_log."
    )

    print(f"Task: {task}")
    try:
        result = await controller.execute_task(task)
        print("\nAgent Output:\n", result)
    except Exception as e:
        print(f"Agent execution requires API key or local model server: {e}")


if __name__ == "__main__":
    print("=== Direct Automation Tool Execution ===")
    run_direct_health_check()
